"""GWAVE cycle-counted *native* Defender 6808 loop (no CPU emulator, no ROM / WAV runtime).

VSNDRM1.SRC labels GWLD, GWAVE, GOUTLP/GPRLP, WVDECA; source waveform
and command tables are imported from the V11 Python source translation.
Cycle counts verified against MAME m6800.cpp cycles_6800[]: GOUTLP's
LDAA direct 3, DECA 2, BNE 4, LDAA indexed 5, STAA extended 5, INX 4,
CPX direct 4, BNE 4. This makes 6*period + 25 clocks per DAC write,
with additional 6 clocks at the end of each waveform cycle.

This is a sound generator for studying original mechanics, not a M6808 emulator.
"""
from __future__ import annotations
from array import array
import math
from williams_sound import WAVES, PATTERNS, VECTORS, RATE, BOARD_CLOCK

class ClockedDAC:
    def __init__(self, duration=1.5, rate=RATE):
        self.rate=rate;self.cap=round(duration*rate);self.cycles=0
        self.out=bytearray();self.last=128
    def write_after(self,value,cycles):
        # The DAC holds the previous level until the next store to $0400.
        self.cycles+=cycles
        n=min(self.cap, round(self.cycles*self.rate/BOARD_CLOCK))-len(self.out)
        if n>0:self.out.extend(bytes((self.last,))*n)
        self.last=value&255
    def pcm(self):
        output=array('h');last=128;state=0.
        alpha=math.exp(-2*math.pi*20/self.rate)
        for v in self.out:
            state=alpha*(state+v-last);last=v
            output.append(max(-32768,min(32767,round(state*85))))
        return output.tobytes()

def gwave(code:int,limit=1.5):
    if code not in VECTORS: raise ValueError(f'no GWAVE vector for {code:02X}')
    packed,packedwave,initial,inc,modcount,pattern=VECTORS[code]
    echo=(packed>>4) or 256
    ncycles=(packed&15) or 256
    widx=(packedwave&15)-1
    wave=list(WAVES[widx]);rom_wave=WAVES[widx]
    dec_count=packedwave>>4
    # Fifth vector byte is the count of frequency bytes. It is NOT merely a
    # hint: V11 played the remainder of the table, radically changing pitch.
    # These literal counts are from VSNDRM1.SRC SVTAB (also checked against
    # the user's original Defender video_sound_rom_1.ic12 ROM).
    pattern_lengths={1:22,2:39,3:1,4:13,5:20,6:15,7:13,8:1,
                     9:3,10:1,11:6,12:6,13:4}
    pattern=list(PATTERNS[pattern])
    if code==13: pattern=[64,16,8,1]   # SPNR immediately followed by COOLDN
    assert len(pattern)>=pattern_lengths[code]
    pattern=pattern[:pattern_lengths[code]]
    first_ptr,end_ptr=0,len(pattern)
    def decay(n):
        for i,ref in enumerate(rom_wave):
            wave[i]=(wave[i]-((ref>>4)*n))&255
    decay(initial)
    dac=ClockedDAC(limit)
    freq_inc=inc&255
    offset=0
    delta_n=modcount or 256
    # Figure from original source: CPX FRQEND before playing current period
    # prevents playback beyond pattern length. Each GEND fades one echo.
    while len(dac.out)<dac.cap:
        for _ in range(echo):
            for period_byte in pattern[first_ptr:end_ptr]:
                p=(period_byte+offset)&255
                if p==0:p=256  # DECA/BNE wrap
                for _ in range(ncycles):
                    for i,value in enumerate(wave):
                        clocks=6*p+25+(6 if i==len(wave)-1 else 0)
                        dac.write_after(value,clocks)
                        if len(dac.out)>=dac.cap:break
                    if len(dac.out)>=dac.cap:break
                if len(dac.out)>=dac.cap:break
            if len(dac.out)>=dac.cap:break
            decay(dec_count)
        if len(dac.out)>=dac.cap or not freq_inc:break
        delta_n-=1
        if delta_n==0:break
        offset=(offset+inc)&255
        # GW0..GW3 scans the currently retained ROM frequency interval and
        # keeps the first contiguous, nonwrapped region. The sign of GDFINC
        # selects the carry condition. The pointer bounds only shrink.
        valid=[]
        for i in range(first_ptr,end_ptr):
            add=pattern[i]+offset
            valid.append(add<256 if inc>0 else (add>255 and (add&255)!=0))
        if not any(valid): break
        start=valid.index(True)
        last=start
        while last<len(valid) and valid[last]:last+=1
        first_ptr+=start
        end_ptr=first_ptr+(last-start)
        if dec_count:
            wave[:]=rom_wave
            decay(initial)
    return dac.pcm()
