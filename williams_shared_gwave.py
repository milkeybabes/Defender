"""Williams 6808 shared GWLD/GWAVE/WVDECA native sound core.

Extracted directly from the user's previously validated Robotron Python port,
whose first 13 source vectors/waveforms coincide with Defender VSNDRM1.SRC.
Original translation algorithm preserved, including DAC timing, zero-order hold,
wave decay, period pointer ranges, and PCM conversion. No ROM CPU emulation.
Experimental F2-only integration: no gameplay audio was changed.
"""
from array import array
from pathlib import Path
import json, math
CLOCK=3579545/4
RATE=48000
TABLES=json.loads(Path(__file__).with_name('williams_shared_tables.json').read_text())
WAVES=TABLES['waveforms']; VECTORS=TABLES['vectors']; FREQ=TABLES['frequency_patterns']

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


def defender_gwave(code: int) -> bytes:
    """Generate PCM for original command $01..$0D via proven shared core.

    Matches Robotron native synthesize(code).pcm().tobytes() identically.
    The MAME WAVs are offline reference only; no sample playback used.
    """
    if not 1 <= code <= 13:
        raise ValueError('shared GWAVE covers commands $01..$0D only')
    d = DAC()
    gwave(d, code - 1)
    d.hold(30)
    return d.pcm().tobytes()
