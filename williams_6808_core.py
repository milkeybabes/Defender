"""Shared 6808 routines carried over from the completed Robotron Python port.

GWLD, GWAVE and WVDECA match Defender VSNDRM1.SRC instruction for
instruction. Other routines are native source-based translations, but their
noise/duty-cycle timing remains subject to MAME validation. This module only
contains routines that exist in Defender, and never loads ROMs or MAME WAVs.
"""
from array import array
from dataclasses import dataclass
from pathlib import Path
import json, math, wave, sys

CLOCK=3579545/4
RATE=48000
TABLES=json.loads(Path(__file__).with_name('williams_6808_tables.json').read_text())
WAVES=TABLES['waveforms']; VECTORS=TABLES['vectors']; FREQ=TABLES['frequency_patterns']; VARS=TABLES['variable_vectors']

def count8(n): return n or 256

class DAC:
    """Time-stamped zero-order hold, resampled to PCM by elapsed board cycles."""
    def __init__(self,rate=RATE,initial=128):
        self.rate=rate; self.value=initial; self.cycles=0; self.data=bytearray()
    def hold(self,cycles):
        self.cycles+=cycles
        n=int(self.cycles*self.rate/CLOCK)-len(self.data)
        if n>0: self.data.extend(bytes([self.value])*n)
    def write(self,value,cycles=0):
        self.hold(cycles); self.value=value&255
    def pcm(self,highpass=True):
        # Approximate AC coupling; no normalization, limiter, or invented envelope.
        out=array('h'); previous=128.; state=0.; alpha=math.exp(-2*math.pi*20/self.rate)
        for v in self.data:
            if highpass: state=alpha*(state+v-previous); previous=v; x=state
            else: x=v-128
            out.append(max(-32768,min(32767,round(x*110))))
        return out

def decay(w,original,factor):
    return [(v-factor*(o>>4))&255 for v,o in zip(w,original)]

def gwave(d,index,initial_offset=0,one_pass=False):
    a,b,pre,inc,steps,n,start=VECTORS[index]
    echoes=count8(a>>4); cycles=count8(a&15); dec=b>>4
    original=WAVES[b&15]; w=decay(original,original,pre)
    stop=start+n; offset=initial_offset&255
    if initial_offset:
        good=[i for i in range(start,stop) if 0<FREQ[i]+initial_offset<256]
        if not good:return
        start=good[0]; stop=next((i for i in range(start,stop) if not 0<FREQ[i]+initial_offset<256),stop)
    # GWAVE / GPLAY / GOUTLP; GEND clips the contiguous valid period range.
    while start<stop:
        for e in range(echoes):
            for i in range(start,stop):
                period=count8((FREQ[i]+offset)&255)
                for c in range(cycles):
                    for j,v in enumerate(w):
                        # DECA/BNE = six cycles; DAC loop = 25 cycles overhead.
                        # Inter-wave padding and period reload are accounted separately.
                        extra=(49 if c else 42) if j==0 else 0
                        d.write(v,25+6*period+extra)
            if dec:
                d.hold(34+len(w)*(56+9*dec)); w=decay(w,original,dec)
            else: d.hold(20)
        if one_pass or not inc: break
        steps=(steps-1)&255
        if not steps: break
        offset=(offset+inc)&255
        valid=lambda i: (0<((FREQ[i]+offset)&255) and FREQ[i]+offset>=256) if inc&128 else FREQ[i]+offset<256
        # Negative offsets require carry and a nonzero sum; positive offsets no carry.
        good=[i for i in range(start,stop) if valid(i)]
        if not good: break
        start=good[0]; stop=next((i for i in range(start,stop) if not valid(i)),stop)
        if dec: w=decay(original,original,pre); d.hold(34+len(w)*(30+9*pre))

@dataclass
class Noise:
    hi:int=0x3c
    lo:int=0
    def step(self,source=None):
        v=self.lo if source is None else source
        c=((v>>3)^self.lo)&1
        old=self.hi; bit=self.lo&1
        self.hi=(old>>1)|(c<<7); self.lo=(self.lo>>1)|((old&1)<<7)
        return bit

def lightning(d,rng,start=1,delta=1,cycles=3):
    # LITEN: complement DAC on feedback bit, delay by current LFREQ.
    d.write(255,16); f=start
    while True:
        for _ in range(cycles):
            if rng.step(): d.write(d.value^255,35)
            else: d.hold(29)
            d.hold(12+6*count8(f))
        f=(f+delta)&255; d.hold(14)
        if not f: break

def turbo(d,rng):
    # MOISE: random bit gates falling amplitude, progressively longer delay.
    amp=255; period=1
    while amp:
        for _ in range(32):
            d.write(amp if rng.step() else 0,41)
            d.hold(12+8*period)
        amp-=1; period+=1; d.hold(24)

def filtered_noise(d,rng,params):
    # FNOISE: 8.8 fixed-point slopes towards the next pseudo-random target.
    # Routine's instruction timing is estimated at branch boundaries.
    distort,minimum,fall,fmax,nhi,nlo=params; samples=nhi*256+nlo or 65536
    flo=0; a=d.value
    while True:
        left=samples
        while left:
            rng.step(a); hi=(fmax&rng.hi)+minimum if distort else fmax; hi&=255
            b=flo; target=rng.lo; d.hold(46)
            up=a<=target
            while left:
                left-=1
                if not left: break
                d.write(a,15)
                if up:
                    s=b+flo; b=s&255; a+=hi+(s>>8)
                    crossed=a>255 or a>target
                else:
                    s=b-flo; b=s&255; a-=hi+(s<0)
                    crossed=a<0 or a<=target
                d.hold(24)
                if crossed: break
            if left: a=target; d.write(a,9)
        if not fall: break  # continuous effects not exported as one-shots
        f=(fmax<<8)|flo; f-=f>>3; fmax,flo=f>>8,f&255
        if not fmax: break
        d.hold(56)

def vari(d,index,low_override=None):
    # VARI: complementary variable duty cycle square wave. A sweep counts DEXs.
    lo,hi,ld,hd,end,sh,sl,mod,amp=VARS[index]
    if low_override is not None: lo=low_override
    d.write(amp,12)
    for _ in range(256):
        lc,hc=lo,hi
        for _ in range(256):
            remaining=(sh<<8)|sl or 65536
            while remaining:
                for period in (lc,hc):
                    d.write(d.value^255,13)
                    n=min(remaining,count8(period)); d.hold(n*14); remaining-=n
                    if not remaining: break
            if not d.value&128: d.write(d.value^255,8)
            lc=(lc+ld)&255; hc=(hc+hd)&255; d.hold(38)
            if hc==end: break
        if not mod: return
        lo=(lo+mod)&255
        if not lo:return

# RADIO, VSNDRM3.SRC: 16-bit phase accumulator and increasing frequency.
RADIO_WAVE=(0x8c,0x5b,0xb6,0x40,0xbf,0x49,0xa4,0x73,0x73,0xa4,0x49,0xbf,0x40,0xb6,0x5b,0x8c)
def radio(d):
    phase=0; freq=100
    while True:
        phase+=freq
        if phase>=65536:
            phase&=65535; freq=(freq+1)&65535
            if not freq: break
        # Equalized branches in the original loop; approximate board cycles.
        d.write(RADIO_WAVE[(phase>>8)&15],59)

