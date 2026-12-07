"""Native visual effects from SAMEXAP7 EWRITE and BLK71 PLEX.
Coordinates in hardware packed columns and raster lines, not scaled sprites.
"""
from dataclasses import dataclass
GLOW=(7,7,7,0x0f,0x3f,0x7f,0xff,0xff)
COLORS=(0xff,0x7f,0x3f,0x37,0x2f,0x27,0x1f,0x17,7,6,5,4,3,2)
GLOW_TICKS=34
FLASH_TICKS=2
PARTICLE_TICKS=56+4*(len(COLORS)-1)
DEATH_TICKS=GLOW_TICKS+FLASH_TICKS+PARTICLE_TICKS+1

def blocks(x,y,w,h,data,size,appear=True):
    """EWRITE: retain 2x2 blocks of the even sprite data; only the gap changes.
    x is a packed column. APPEAR center uses the original screen-dependent MUL.
    Return screen pixel x, y, two original packed bytes.
    """
    off=((((x*0xda)>>8)*2)&255)*w>>8 if appear else w//2
    yo=h//2;cy=y+yo;cx=x+off
    firstx=cx-off*size;firsty=cy-(yo//2)*2*size-(yo&1)
    # EWRITE skips columns off the visible playfield, and pairs above scanner.
    for c in range(w):
        col=firstx+c*size
        if not 0<=col<=0x98:continue
        for r in range(0,h,2):
            yy=firsty+r*size
            if not 42<=yy<=255:continue
            # DONE blanks the center block.
            if col==cx and yy==cy-(yo&1):continue
            yield col*2,yy,data[c*h+r],data[c*h+r+1] if r+1<h else 0

def rng_step(s):
    lo=s&255;carry=(((lo>>1)^lo)>>1)&1
    return (s>>1)|(carry<<15)

@dataclass
class Piece:
    x:int;y:int;vx:int;vy:int
    draw:bool=False

class PlayerExplosion:
    """PLEX fixed-seed velocities, 128 pieces, packed-column Q8.8 positions."""
    def __init__(self,x,y):
        self.age=0;self.pieces=[];self.erased=set();s1=0x0808;s2=0x1732
        while len(self.pieces)<128:
            s1=rng_step(s1);s2=rng_step(s2)
            vx=(((s1>>8)&1)-1)*256+(s1&255)
            vy=(((s2>>8)&3)-2)*256+(s2&255)
            ax=vx if vx>=0 else ~vx;ay=vy if vy>=0 else ~vy
            if ax+ay//2>=0x16a:continue
            self.pieces.append(Piece(x<<8,y<<8,vx,vy))
    @property
    def color(self):
        return COLORS[min(len(COLORS)-1,max(0,(self.age-57)//4+1))] if self.age>56 else COLORS[0]
    def step(self):
        self.age+=1
        for p in self.pieces:
            # BLK71 PLEX PX2 clears the *previous* screen address before
            # updating the particle.  STX ,U / STX $100,U blank two rows in
            # each of two adjacent packed-byte columns (four raster pixels).
            # These writes persist in Williams framebuffer RAM; they must not
            # be repaired by the Python renderer's reconstructed BGOUT terrain.
            if p.draw:
                col=p.x>>8;row=p.y>>8
                self.erased.add((col,row))
            p.draw=False;y=(p.y+p.vy)&65535
            if y>>8<42:continue
            p.y=y;x=(p.x+p.vx)&65535
            if x>>8>0x98:continue
            p.x=x;p.draw=True
    def packed_pieces(self):
        """BLK71 PX6: exact left/right packed-nibble drawing flavours."""
        for p in self.pieces:
            if not p.draw:continue
            x=2*(p.x>>8);y=p.y>>8
            if p.x&0x80:
                # right flavour: $0B0B in column X, $B0B0 in column X+1
                yield x,y,0x0b,0x0b,0xb0,0xb0
            else:
                # left flavour: $BBBB in column X
                yield x,y,0xbb,0xbb,None,None
    def points(self):
        # Backwards-compatible inspection API; packed_pieces is authoritative.
        for p in self.pieces:
            if p.draw:yield 2*(p.x>>8)+int(bool(p.x&128)),p.y>>8


@dataclass
class EnemyExplosion:
    """SAMEXAP7 EXST/EXPU: expanding original packed sprite, not particles.

    X and center are captured in packed columns. Scroll compensation uses
    BGL masked to $FFC0 exactly as EXPU3, including planetary wraparound.
    Collision center is supplied in raster pixel coordinates when available.
    """
    x:int
    y:int
    w:int
    h:int
    data:bytes
    camera:int
    cx:int
    cy:int
    rsize:int=0x0100

    @classmethod
    def start(cls,world_x,y,w,h,data,bgl,hit=None):
        rel=(world_x-bgl)&0xffff
        if rel>=0x2700:return None  # EXST allows high byte through $26
        x=rel>>6
        cx,cy=(hit[0]//2,hit[1]) if hit is not None else (x+w//2,y+h//2)
        if not (x<=cx<x+w and y<=cy<y+h):cx,cy=x+w//2,y+h//2
        return cls(x,y,w,h,bytes(data),bgl&0xffc0,cx,cy)

    @property
    def size(self):return self.rsize>>8

    def step(self):
        self.rsize+=0xaa
        return self.size<=0x30

    def shift(self,bgl):
        delta=((self.camera-(bgl&0xffc0)+0x8000)&0xffff)-0x8000
        return delta>>6

    def center(self,bgl):
        return 2*(self.cx+self.shift(bgl)),self.cy-((self.cy-self.y)&1)

    def blocks(self,bgl):
        """EWRITE: retain each 2x2 group and expand gaps in packed columns.
        The center erase is performed after drawing, by the renderer.
        """
        size=self.size
        if not 1<=size<=0x30:return
        cx=self.cx+self.shift(bgl);yo=self.cy-self.y
        firstx=cx-(self.cx-self.x)*size
        firsty=self.cy-(yo//2)*2*size-(yo&1)
        for c in range(self.w):
            col=firstx+c*size
            if not 0<=col<=0x98:continue
            for r in range(0,self.h,2):
                yy=firsty+r*size
                if not 42<=yy<=255:continue
                b=self.data[c*self.h+r]
                b1=self.data[c*self.h+r+1] if r+1<self.h else 0
                yield col*2,yy,b,b1
