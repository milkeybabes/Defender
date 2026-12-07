"""Defender VSNDRM1 TURBO/NOISE ($14) and THRUST/FNOISE ($16).
Native DAC generation; approximate loop-cycle timing/AC coupling, not validated
against MAME. No recorded samples or ROM needed.
"""
from array import array
import math
CLOCK=3579545/4; RATE=48000
class DAC:
    def __init__(self): self.cycles=0;self.raw=bytearray();self.value=128
    def put(self,v,cycles):
        self.value=v&255;self.cycles+=cycles
        n=int(self.cycles*RATE/CLOCK)-len(self.raw)
        if n>0:self.raw.extend(bytes([self.value])*n)
    def pcm(self):
        out=array('h');last=128;state=0;alpha=math.exp(-2*math.pi*20/RATE)
        for v in self.raw:
            state=alpha*(state+v-last);last=v;out.append(max(-32768,min(32767,round(state*105))))
        return out.tobytes()
class RNG:
    def __init__(self):self.hi=0x3c;self.lo=0
    def step(self,src=None):
        c=(((self.lo if src is None else src)>>3)^self.lo)&1
        old=self.hi;bit=self.lo&1;self.hi=(old>>1)|(c<<7);self.lo=(self.lo>>1)|((old&1)<<7)
        return bit

def laser():
    d=DAC();r=RNG();period=1
    for amp in range(255,0,-1):
        for _ in range(32):d.put(amp if r.step() else 0,53+8*period)
        period+=1
    return d.pcm()
def thrust():
    d=DAC();r=RNG();a=128
    while len(d.raw)<RATE*2:
        r.step(a);t=r.lo
        while a!=t:
            d.put(a,39);a=min(t,a+3) if a<t else max(t,a-3)
        d.put(t,55)
    return d.pcm()

def lightning(start=0xc0,delta=-2,count=16):
    """VSNDRM1 LITEN/LITE/APPEAR: randomized DAC inversion and changing period."""
    d=DAC();r=RNG();period=start;v=255
    while period:
        for _ in range(count):
            if r.step():v^=255
            d.put(v,42+4*period)
        period=(period+delta)&255
    return d.pcm()

def appear():return lightning()

def death_sound():
    """PDSND: two lightning commands (8 ticks each), then CANNON ($17).
    DAC cycle timing and filter approximated as in the earlier audio routines."""
    first=lightning(1,1,3)[:2*round(RATE*8/(3125/52))]
    # FNOISE/CANNON: distorted random target slope, with decaying 8.8 frequency.
    d=DAC();r=RNG();a=128;freq=0xff00
    while freq>7 and len(d.raw)<RATE*2:
        for i in range(1000):
            r.step(a);target=r.lo;step=max(1,(freq>>8)&r.hi)
            while a!=target:
                d.put(a,39);a=min(target,a+step) if a<target else max(target,a-step)
            d.put(a,55)
            if len(d.raw)>=RATE*2:break
        freq-=freq>>3
    return first*2+d.pcm()


def terrain_sound():
    """TBSND: TURBO 4 ticks, LIGHTNING twice for 6 ticks, CANNON twice for 10.
    Native DAC approximations; command timing follows the game source."""
    def clip(data,ticks):
        n=2*round(RATE*ticks/(3125/52));return (data+b'\x00'*n)[:n]
    cannon=death_sound()[4*round(RATE*8/(3125/52)):]
    return clip(laser(),4)+clip(lightning(1,1,3),6)*2+clip(cannon,10)*2


def smart_bomb_sound():
    """SBSND: six lightning commands at 4 ticks, then CANNON (16 ticks).
    Uses the existing approximate sound-board DAC synthesis."""
    def clip(data,ticks):
        n=2*round(RATE*ticks/(3125/52));return (data+b'\x00'*n)[:n]
    cannon=death_sound()[4*round(RATE*8/(3125/52)):]
    return clip(lightning(1,1,3),4)*6+clip(cannon,16)
