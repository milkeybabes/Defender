"""Native translation of Williams Defender VSNDRM1.SRC GWAVE ($01-$0D).

Independent from the MAME WAV references. The Williams 6808 *algorithm* is
translated, not CPU-emulated. Timing of the tight 6808 DAC loop is a calibrated
estimate pending one-to-one capture comparison. Effects here are diagnostic
until validated, not replacements for the approved V07 sounds.
"""
from __future__ import annotations
from array import array
import math

RATE = 48000
BOARD_CLOCK = 3579545 / 4
WAVES = (
  (127,217,255,217,127,36,0,36),
  (0,64,128,0,255,0,128,64),
  (127,176,217,245,255,245,217,176,127,78,36,9,0,9,36,78),
  (127,197,236,231,191,141,109,106,127,148,146,113,64,23,18,57),
  (255,255,255,255,0,0,0,0,255,255,255,255,0,0,0,0),
  (138,149,160,171,181,191,200,209,218,225,232,238,243,247,251,253,254,255,
   254,253,251,247,243,238,232,225,218,209,200,191,181,171,160,149,138,127,
   117,106,95,84,74,64,55,46,37,30,23,17,12,8,4,2,1,0,1,2,4,8,12,17,23,
   30,37,46,55,64,74,84,95,106,117,127),
  (89,123,152,172,179,172,152,123,89,55,25,6,0,6,25,55),
)
PATTERNS = {
 'hbdsnd': (1,1,2,2,4,4,8,8,16,32,40,48,56,64,72,80,96,112,128,160,176,192),
 'stdsnd': (1,1,1,1,2,2,3,3,4,4,5,6,8,10,12,16,20,24,32,48,64,80,64,48,32,16,12,10,8,7,6,5,4,3,2,2,1,1,1),
 'swpat': (8,), # alias SWPAT at beginning of BBSND
 'spnsnd': (1,1,2,2,3,4,5,6,7,8,9,10,12),
 'bbsnd': (8,64)*10,
 'hbesnd': (1,2,4,8,9,10,11,12,14,15,16,18,20,22,24),
 'spnr': (64,),
 'cooldn': (16,8,1),
 'ed10': (7,8,9,10,12,8),
 'ed13': (23,24,25,26,27,28),
}
# command: (GECHO:GCCNT, GECDEC:WAVE, PREDECA, signed freq inc,
#           frequency mod count, pattern key). Source SVTAB 1..13.
VECTORS = {
 1:(0x81,0x24,0,0,0,'hbdsnd'),
 2:(0x12,0x05,0x1a,-1,0,'stdsnd'),
 3:(0x11,0x05,0x11,1,15,'swpat'),
 4:(0x11,0x31,0,1,0,'spnsnd'),
 5:(0xf4,0x12,0,0,0,'bbsnd'),
 6:(0x41,0x45,0,0,0,'hbesnd'),
 7:(0x21,0x35,0x11,-1,0,'spnsnd'),
 8:(0x15,0x00,0,-3,0,'spnr'),
 9:(0x31,0x11,0,1,0,'cooldn'),
 10:(0x01,0x15,1,1,1,'bbsnd'),
 11:(0xf6,0x53,3,0,2,'ed10'),
 12:(0x6a,0x10,2,0,2,'ed13'),
 13:(0x1f,0x12,0,-1,16,'spnr'),
}

class ClockedDAC:
    """Cycle-clocked original 8-bit DAC held between writes; AC coupled."""
    def __init__(self, limit=2.5, rate=RATE):
        self.rate=rate;self.limit=round(limit*rate);self.cycles=0;self.samples=bytearray()
    def emit(self,value,elapsed_cycles):
        self.cycles+=max(1,elapsed_cycles)
        n=min(self.limit, round(self.cycles*self.rate/BOARD_CLOCK))-len(self.samples)
        if n>0:self.samples.extend(bytes((value & 255,))*n)
    def pcm(self):
        output=array('h');last=128;state=0.0
        alpha=math.exp(-2*math.pi*20/self.rate)
        for v in self.samples:
            state=alpha*(state+v-last);last=v
            output.append(max(-32768,min(32767,round(state*90))))
        return output.tobytes()

def gwave(code:int, limit=1.5, cycle_multiplier=1.0)->bytes:
    """Source-routine GWLD->GWAVE->WVDECA. Only 01-0D commands supported.

    Calibration flag adjusts estimated 6808 inner loop time without changing
    original wave values, frequency vectors or process order.
    """
    echo_cycle,dec_wave,predec,inc,modcount,pattern=VECTORS[code]
    echo=(echo_cycle>>4) or 256
    cycle=(echo_cycle & 15) or 256
    wave=list(WAVES[(dec_wave&15)-1])
    decr=dec_wave>>4
    freq=list(PATTERNS[pattern]);offset=0
    dac=ClockedDAC(limit)
    def decay(n):
        nonlocal wave
        if n:
            # VSNDRM1 WVDECA subtracts each ROM-waveform value's high nibble,
            # repeated n times; byte arithmetic wraps on underflow.
            orig=WAVES[(dec_wave&15)-1]
            wave=[(w-((a>>4)*n))&255 for w,a in zip(wave,orig)]
    decay(predec)
    reps=modcount or 256
    while len(dac.samples)<dac.limit:
        for _ in range(echo):
            for period_byte in freq:
                period=(period_byte+offset)&255
                # GOUTLP uses an 8-bit DEC/BNE loop; zero wraps to 256.
                for _ in range(cycle):
                    for value in wave:
                        wait=(period or 256)*5+25
                        dac.emit(value,round(wait*cycle_multiplier))
                        if len(dac.samples)>=dac.limit:break
                    if len(dac.samples)>=dac.limit:break
                if len(dac.samples)>=dac.limit:break
            if len(dac.samples)>=dac.limit:break
            decay(decr)
        if len(dac.samples)>=dac.limit or inc==0:break
        reps-=1
        if reps==0:break
        offset=(offset+inc)&255
        # ROM termination scans frequency periods for wrap crossings.
        new_freq=[p for p in freq if 0 < ((p+offset)&255)<256]
        if not new_freq:break
        freq=new_freq
        if decr:wave=list(WAVES[(dec_wave&15)-1]);decay(predec)
    return dac.pcm()

SOURCE_NAMES={
  1:'Baiter hit',2:'GWAVE 02',3:'Lander shooting',4:'GWAVE 04',
  5:'Pod hit',6:'Lander destroyed',7:'UFO/Swarmer hit',8:'Astronaut caught',
  9:'Mutant shooting',10:'Start one player',11:'Start two players / pickup',
  12:'Swarmer shooting',13:'GWAVE 0D',14:'Spinner',15:'Background 1',
  16:'Background 2',17:'Lightning',18:'Bonus',19:'End background',
  20:'Laser',21:'Appear',22:'Thrust',23:'Cannon / death',24:'Grab',
  25:'Coin',26:'Astronaut scream',27:'Organ tune',28:'Organ note',
  29:'Variable sound',30:'Extra life',31:'Astronaut land',
}
