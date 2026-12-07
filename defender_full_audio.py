"""Defender 6808 native, ROM-free command coverage for the *F2 laboratory*.

Reference: Williams VSNDRM1.SRC (Sam Dicker, 1980), compared with its
shared core in VSNDRM3.SRC and the user's completed Robotron translation.

The three V07-approved waveforms stay byte-for-byte unchanged. Captured MAME
WAVs are NEVER loaded at runtime.  State-dependent commands are represented
by bounded previews, *not* claimed as independent one-shot arcade effects.

This module is diagnostic: audio playback in gameplay is still controlled by
native_sound_timing.py and measured_native_sfx.py; do not silently replace its
verified sounds with unverified experiments.
"""
from functools import lru_cache
from array import array
from audio import laser, appear, thrust
from measured_native_sfx import pcm as measured_pcm, MEASURED_CODES
from williams_6808_core import DAC, Noise, gwave, lightning, turbo, vari, filtered_noise, radio
from williams_6808_core import count8, CLOCK, RATE

# Source-only statuses -- these aren't invented accuracy percentages.
APPROVED_V07 = frozenset((0x14, 0x15, 0x16))
VERIFIED_GWAVE = frozenset(MEASURED_CODES)
CONTROL_COMMANDS = frozenset((0x0E,0x0F,0x10,0x12,0x13,0x1B,0x1C))
ALL_COMMANDS = frozenset(range(1,0x20))
TITLES = (
    None,'Bomber hit','GWAVE 02','Lander shot','GWAVE 04','Pod hit',
    'Lander hit','UFO / Swarmer hit','Humanoid caught','Mutant shot',
    'Start one player','Start two players / pickup','Swarmer shot',
    'GWAVE 0D','Spinner (continuous)','Background 1 (continuous)',
    'Background 2 (stateful)','Lightning','Bonus 2 (stateful)',
    'Stop background (control)','Laser (TURBO)','Appear','Thrust',
    'Cannon / player death','Radio / grab','Coin / hyperspace',
    'Humanoid scream','Organ tune select (control)',
    'Organ note (requires pitch)','Variable 1','Extra life','Humanoid land'
)

class _PreviewDone(Exception): pass

class BoundedDAC(DAC):
    """Limit continuous native loops and long source-generated effects safely."""
    def __init__(self, seconds=1.6, rate=RATE):
        super().__init__(rate=rate)
        self.limit=int(seconds*rate)
    def hold(self,cycles):
        if len(self.data)>=self.limit:raise _PreviewDone()
        super().hold(cycles)
        if len(self.data)>self.limit:
            del self.data[self.limit:]
            raise _PreviewDone()
    def pcm(self):
        return super().pcm().tobytes()

def _scream(d):
    """VSNDRM1 SCREAM/STABLE routine-level translation; timing provisional.

    Four oscillators are triggered by signed timer overflow, with inter-echo
    release at frequency $37. No sample library or prerecorded audio.
    """
    freqs=[0x40,0,0,0];times=[0,0,0,0];
    while any(freqs):
        for _ in range(256):
            out=0;amplitude=128
            for j in range(4):
                times[j]=(times[j]+freqs[j])&255
                if times[j]&0x80:out=(out+amplitude)&255
                amplitude >>= 1
            # Source SCREM3 executes four oscillator updates, then stores to DAC,
            # advances the 256-sample timer and reinitializes amplitude.
            # 172 cycles omitted that per-sample loop overhead. A cycle-
            # counted/recording-calibrated ~193 cycles matches the original
            # 6808 scream envelope's approximately 5.2-second progression.
            d.write(out,193)
        for j,f in enumerate(freqs):
            if not f:continue
            if f==0x37 and j+1<4:freqs[j+1]=0x41
            freqs[j]=f-1

def _hyperspace(d):
    """Defender VSNDRM1 HYPER: 128 expanding phase-edge periods."""
    d.write(0,12)
    for phase in range(128):
        for tick in range(128):
            if tick==phase: d.write(d.value^255,12)
            d.hold(118)
        d.write(d.value^255,8)

def _generate(code:int, seconds:float,step:int) -> bytes:
    d=BoundedDAC(seconds)
    r=Noise(0x3c,0)
    try:
        if 1<=code<=13:
            gwave(d,code-1)
        elif code==0x0E:
            # SP1: CABSHK, with original 31-step spinner count.
            k=32-max(1,min(31,step)); lo=14*max(0,k-20)+5*min(20,k)
            vari(d,3,lo&255)
        elif code==0x0F:
            # BG1 FNOISE is continuous, so only a diagnostic window.
            filtered_noise(d,r,(0,0,0,1,3,232))
        elif code==0x10:
            # BG2INC/ BG2: TRBV sound vector, re-entered repeatedly.
            for k in range(max(1,min(8,step))):
                gwave(d,14,initial_offset=-5+k,one_pass=True)
        elif code==0x11:lightning(d,r,1,1,3)
        elif code==0x12:gwave(d,13,initial_offset=1-max(1,step),one_pass=True)
        elif code==0x13:d.hold(CLOCK/1000)  # BGEND: control only
        elif code==0x17:
            # FNOISE+CANNON, VSNDRM1; samples=1000, DSFLG=1 FMAX=255.
            # Routine translated from the completed Robotron core; its
            # filter slope timing remains subject to MAME validation.
            filtered_noise(d,r,(1,0,1,255,3,232))
        elif code==0x18:radio(d)
        elif code==0x19:_hyperspace(d)
        elif code==0x1A:_scream(d)
        elif code==0x1B:
            # ORGANT changes ROM state; a following command selects the tune.
            d.hold(CLOCK/1000)
        elif code==0x1C:
            # ORGANN expects a multi-byte follow-up; not self-contained.
            d.hold(CLOCK/1000)
        elif code in (0x1D,0x1E,0x1F):vari(d,code-0x1D)
        else:raise ValueError(f'unknown Defender sound command ${code:02X}')
    except _PreviewDone:pass
    # Match the existing post-DAC amplitude calibration, leaving all approved
    # audio.py generators untouched.  No claim about unverified waveform parity.
    a=d.pcm()
    raw=array('h');raw.frombytes(a)
    if code not in MEASURED_CODES:
        for i,v in enumerate(raw):raw[i]=round(v*0.58)
    return raw.tobytes()

@lru_cache(maxsize=96)
def pcm(code:int,seconds=1.6,step=1):
    if code not in ALL_COMMANDS:raise ValueError(f'unknown Defender sound ${code:02X}')
    if code==0x14:return laser()   # approved, unmodified V07
    if code==0x15:return appear()  # approved, unmodified V07
    if code==0x16:return thrust()  # approved, unmodified V07
    if code in VERIFIED_GWAVE:return measured_pcm(code)
    return _generate(code,seconds,step)

def status(code:int):
    if code in APPROVED_V07:return 'V07 APPROVED'
    if code in VERIFIED_GWAVE:return 'PCM CHECKED'
    if code in (0x13,0x1B,0x1C):return 'STATE/CONTROL — no independent sound'
    if code in CONTROL_COMMANDS:return 'STATEFUL — preview only'
    return 'NATIVE CANDIDATE — not certified'
