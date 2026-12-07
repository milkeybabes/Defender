"""Native source-table Defender Hall of Fame organ tunes (VSNDRM1 ORGTAB).

Original AMODE1 HALLOF sends $24 (ORGANT), then $3E (Phantom) for
Today's qualifiers, or $3D (Toccata) for a new first-place score.
No recordings or music libraries. Oscillator output follows ORGAN1 and
original note masks and durations. The RAM delay loop is cycle-estimated,
so timing/PCM is still subject to MAME verification.
"""
from functools import lru_cache
from williams_6808_core import DAC

# TAF, TA, TBF, TB, TC, TCS, TD, TEF, TE, TF, TFS, TG in VSNDRM1,
# each is halved by the assembler's !>1 expression.
TICKS={'A':36780//2,'BF':38967//2,'CS':46340//2,'D':49096//2,
       'E':55108//2,'F':58385//2,'FS':61857//2,'G':65535//2}
# ORGTAB source: oscillator mask/delay, base note, denominator and multiplier.
PHANTOM=(
 (0x7F1D,'D',6,1), (0x7F23,'CS',6,1), (0xFE08,'FS',3,2),
)
TOCCATA=(
 (0x3E3F,'A',32,1),(0x7C04,'G',32,1),(0x3E3F,'A',8,5),
 (0x7C12,'E',8,1),(0x7C0D,'F',8,1),(0x7C23,'CS',8,1),
 (0x7C1D,'D',16,7),(0x7C3F,'A',32,1),(0xF804,'G',32,1),
 (0x7C3F,'A',8,5),(0xF812,'E',8,1),(0xF80D,'F',8,1),
 (0xF823,'CS',8,1),(0xF81D,'D',4,2),(0xF823,'CS',16,1),
 (0xF812,'E',16,1),(0xF804,'G',16,1),(0x7C37,'BF',16,1),
 (0x7C23,'CS',16,1),(0x7C12,'E',16,1),(0x3E04,'G',16,1),
 (0x3E37,'BF',16,1),(0x3E23,'CS',16,1),(0x1F12,'E',16,1),
 (0x1F04,'G',16,1),(0x1F37,'BF',16,1),(0x1F23,'CS',4,1),
 (0xFE1D,'D',4,1),(0x7F37,'BF',4,1),(0x7F3F,'A',8,1),
 (0xFE04,'G',8,1),(0xFE0D,'F',8,1),(0xFE23,'CS',8,1),
 (0xFE1D,'D',4,4),
)

def duration(note):
    mask_delay,n,den,mul=note
    # 6800 assembler integer math uses left-to-right truncation.
    return (TICKS[n]//den)*mul

@lru_cache(maxsize=2)
def organ_pcm(top_score=False):
    """48 kHz mono signed 16-bit, uninterrupted by main-CPU SNDSEQ windows."""
    notes=TOCCATA if top_score else PHANTOM
    d=DAC(); phase=0
    for mask_delay,n,den,mul in notes:
        mask,delay=divmod(mask_delay,256)
        # ORGANL installs a programmable RAM delay loop. This is a close
        # timing estimate, NOT an assertion of 6808 cycle-perfect parity.
        cycles=50+delay
        for _ in range(duration((mask_delay,n,den,mul))):
            phase=(phase+1)&255
            value=((phase & mask).bit_count()<<4)&255
            d.write(value,cycles)
    d.hold(40)
    return d.pcm().tobytes()
