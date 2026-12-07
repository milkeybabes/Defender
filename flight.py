"""Native fixed-point translation of DEFA7 PLAYER and BLK71 terrain.
No CPU or memory-bus emulation. All coordinates retain source units.
"""
from collections import deque
from dataclasses import dataclass, field
import random
from assets import TDATA, MTERR
from rng import RandomSource
RATE=3125/52
WORLD=2048
MASK=0xffff

def signed(n,bits=16):
    n&=(1<<bits)-1
    return n-(1<<bits) if n&(1<<(bits-1)) else n

def decode_terrain():
    y=0xe0; a=[]
    for byte in TDATA:
        for b in range(7,-1,-1):
            a.append(y); y+=-1 if byte&(1<<b) else 1
    assert len(a)==WORLD and y==0xe0
    return tuple(a)
HEIGHTS=decode_terrain()
ALTITUDE=HEIGHTS[::2]  # BGALT samples every two bits

class Terrain:
    """Two 152-pair rolling caches, equivalent geometry to TERTF0/1.
    Python deques replace duplicated three-byte ring records and stack streaming.
    """
    N=152
    def __init__(self, bgl=0):
        self.base=(bgl>>5)&~1
        self.cache=[deque(self.pair(self.base+p+2*i) for i in range(self.N)) for p in (0,1)]
    @staticmethod
    def pair(x):return HEIGHTS[x%WORLD],HEIGHTS[(x+1)%WORLD]
    def advance(self,bgl):
        target=(bgl>>5)&~1
        steps=((target-self.base+1024)%2048-1024)//2
        if abs(steps)>=self.N:
            self.__init__(bgl);return
        while steps>0:
            for p,c in enumerate(self.cache):
                c.popleft();c.append(self.pair(self.base+p+2*self.N))
            self.base=(self.base+2)%WORLD;steps-=1
        while steps<0:
            self.base=(self.base-2)%WORLD
            for p,c in enumerate(self.cache):
                c.pop();c.appendleft(self.pair(self.base+p))
            steps+=1
    def columns(self,bgl):
        self.advance(bgl)
        return self.cache[(bgl>>5)&1]

@dataclass
class Fizzle:
    """FISS: 32 shared packed-byte masks; FISX advances by three per wake.
    The bit mapping is original; the seed sequence is provisional until boot RNG parity.
    """
    table:bytes=field(default_factory=lambda: bytes(
        ((n&1) | ((n&2)<<3)) for n in _fizzle_random()))
    index:int=0
    def take(self):
        if self.index>=len(self.table)-3:self.index=0
        result=self.table[self.index:self.index+3]
        self.index+=3
        return result

def _fizzle_random():
    rng=random.Random(0)
    return [rng.randrange(256) for _ in range(32)]

@dataclass
class Laser:
    """LASR/LASL: three independent packed-column cursors.
    Coordinates are expressed in pixels, so one packed-byte step is two pixels.
    """
    head:int; tail:int; y:int; direction:int
    fizz:int=field(init=False)
    cells:dict=field(default_factory=dict)
    def __post_init__(self):self.fizz=self.head
    def step(self, fizzle):
        if (self.direction>0 and self.head>=0x98*2) or (self.direction<0 and self.head<=5*2):
            self.cells.clear();return False
        stride=2*self.direction
        # LASR1/LASL1: four packed columns plus white tip.
        for i in range(4):self.cells[self.head+i*stride]=0x11
        self.head+=4*stride
        self.cells[self.head]=0x99
        # LASR3/LASL3: overwrite three existing columns with shared masks.
        for b in fizzle.take():
            if b:self.cells[self.fizz]=b
            else:self.cells.pop(self.fizz,None)
            self.fizz+=stride
        # CLR [PD+4,U]; INC/DEC PD+4,U: erase one packed column.
        self.cells.pop(self.tail,None)
        self.tail+=stride
        return True

@dataclass
class Flight:
    bgl:int=0
    plax16:int=0x2000
    play16:int=0x8000
    plaxv:int=0 # signed 24-bit velocity (upper word is world displacement)
    playv:int=0
    direction:int=1
    bgdelt:int=0
    plabx:int=0x800
    tick:int=0
    reverse_lock:int=0
    lasers:list=field(default_factory=list)
    fizzle:Fizzle=field(default_factory=Fizzle)
    last_fire:bool=False
    terrain:Terrain=field(default_factory=Terrain)
    stars:list=field(default_factory=list)
    def __post_init__(self):
        # STINIT: rejection sampling using the native RAND arithmetic.
        # Separate initialization stream until complete boot RNG parity.
        self.star_rng=RandomSource()
        self.stars=[]
        for i in range(16):
            x=self.star_rng.rand()
            while x>=0x9c:x=self.star_rng.rand()
            y=self.star_rng.rand()
            while not 42<y<=0xa8:y=self.star_rng.rand()
            self.stars.append((x,y,i%8))
        self.star_output=None
        self.star_erase=None

    def update_stars(self,old):
        """STOUT/SBLNK. Plot first, then change one record for next tick.
        Old screen addresses are implicitly erased by frame reconstruction.
        """
        self.star_erase=None
        delta=signed((old&0xff80)-(self.bgl&0xff80))//128
        moved=[]
        for x,y,c in self.stars:
            x=(x+delta)&255
            if x>=0x9c:x=0 if x<=0xc0 else 0x9b
            moved.append((x,y,c))
        self.stars=moved
        self.star_output=tuple(moved)
        if not moved:return
        # On gameplay ticks STOUT precedes the executive RAND update.
        rng=getattr(self,'rng',self.star_rng)
        seed=rng.seed
        i=(seed&0x3c)>>2
        if i<len(moved):
            x,y,c=moved[i]
            c=(c+1)&7
            if not seed&1:
                self.star_erase=(x,y)
                # SBL00: normalize high relocation values, omitting the
                # source's incidental write to unrelated RAM at $A0xx.
                x=seed if seed<0x98 else seed-0x84
                if not getattr(self,'planet',True):y=(rng.lo&0x3f)*3+42
            self.stars[i]=(x,y,c)
        if rng is self.star_rng:rng.rand()

    def star_pixels(self):
        """Current packed-column output followed by SBLNK erasure."""
        records=self.stars if self.star_output is None else self.star_output
        # Tests and debug tools can explicitly suppress all stars.
        if not self.stars:return ()
        return tuple(records)
    @property
    def screen_x(self): return self.plax16>>7
    @property
    def screen_y(self): return self.play16>>8
    @property
    def world_x(self): return self.plabx/32
    @property
    def velocity(self): return signed(self.plaxv>>8)/32
    def step(self,thrust=False,up=False,down=False,reverse=False,fire=False):
        # PRDISP / OFF86 erases the previous packed screen rectangle.
        self.old_ship_rect=((self.plax16>>8)*2,self.screen_y,16,6)
        old=self.bgl
        # PL00: subtract 4 times negative upper word from the 24-bit value.
        v=signed(self.plaxv>>8)
        self.plaxv=signed(self.plaxv-4*v+(0x300*self.direction if thrust else 0),24)
        v=signed(self.plaxv>>8)
        # PLAY1: arithmetic shift right twice, then split the low byte by two.
        # PCX is signed Q8.8 target displacement (1/8 of upper word in packed units).
        mapped=(v>>2)*128
        if (self.direction==1 and v<0) or (self.direction==-1 and v>=0):mapped=0
        target=(0x2000 if self.direction==1 else 0x7000)+mapped
        diff=target-self.plax16
        self.bgdelt=0
        if diff>0x100:
            self.plax16+=0x100;self.bgdelt=0x40
        elif diff<=-0x100:
            self.plax16-=0x100;self.bgdelt=-0x40
        else:self.plax16=target
        v=max(-0x100,min(0x100,v))
        self.plaxv=(v<<8)|(self.plaxv&255)
        self.bgl=(old+v-self.bgdelt)&MASK
        self.plabx=(self.bgl+((self.plax16>>2)&0xffe0))&MASK
        # PLAUP/PLADN: immediate 1-pixel step on start, then +1/32 px/tick.
        y=self.screen_y
        if up:
            if y>43:
                self.playv=max(-0x200,self.playv-8) if self.playv<0 else -0x100
                self.play16+=self.playv
        elif down:
            if y<238:
                self.playv=min(0x200,self.playv+8) if self.playv>0 else 0x100
                self.play16+=self.playv
        else:self.playv=0
        # REV debounce: held switch is latched; five quiet ticks after release.
        # PRDISP commits new direction after PLAYER's current tick.
        if reverse:
            if not self.reverse_lock:self.direction=-self.direction
            self.reverse_lock=6
        elif self.reverse_lock:self.reverse_lock-=1
        self.update_stars(old)
        self.lasers=[l for l in self.lasers if l.step(self.fizzle)]
        if fire and not self.last_fire and len(self.lasers)<4:
            x=(self.plax16>>8)*2+(14 if self.direction>0 else 0)
            l=Laser(x,x,self.screen_y+4,self.direction)
            if l.step(self.fizzle):self.lasers.append(l)
        self.last_fire=fire
        self.tick+=1
        self.terrain.advance(self.bgl)
    def scanner_records(self):
        left=(self.bgl-(0x8000-150*32))&MASK
        offset=left>>10
        return [tuple(MTERR[3*((i+offset)%64):3*((i+offset)%64)+3]) for i in range(64)]
