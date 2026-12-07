"""MAME-measured native Williams effects (NO recorded audio at runtime).

The original Robotron-derived GWLD/GWAVE engine is unmodified.  Comparison
against the user's raw, frame-triggered Defender recordings identified an
approximately constant DAC-to-MAME gain ratio of 0.57-0.59 for commands with
high direct waveform correlation.  Only this playback-level calibration is
applied here, independently of the approved V07 wave generators.
"""
from array import array
from functools import lru_cache
from williams_shared_gwave import defender_gwave

# Match MAME's existing route/mixer scale for the well-correlated commands.
# Leave original DAC synthesis unchanged, and do not use these references
# as playback buffers.
GAIN = 0.58

# Independently confirmed (short-window normalized correlation >= 0.95).
# Others remain experimental F2-only until their command capture is isolated.
MEASURED_CODES = frozenset((0x01,0x05,0x06,0x08,0x0c,0x0d))

@lru_cache(maxsize=16)
def pcm(command):
    """Native 6808 16-bit mono PCM, MAME-volume-calibrated for approved codes."""
    if command not in MEASURED_CODES:
        raise ValueError(f'${command:02X} has not passed the waveform agreement test')
    data=array('h');data.frombytes(defender_gwave(command))
    for i,x in enumerate(data):data[i]=round(x*GAIN)
    return data.tobytes()

# Event names are the native World.events[] strings.
# Williams DEFA7/DEFB6 6809 SNDLD sequence slots:
#   priorities D0 for enemy hits, E0 for catch, C0 for Swarmer fire.
# Wave windows are durations *for the 6809 command scheduler*, not proof
# of the isolated 6808 DAC sequence's length.
EVENTS = {
    'enemy_hit:bomber': (0x01, 0xD0, 10),  # TIHSND
    'enemy_hit:pod':    (0x05, 0xD0, 16),  # PRHSND
    'enemy_hit:lander': (0x06, 0xD0, 10),  # LHSND
    'enemy_fire:swarmer':(0x0C,0xC0,24),  # SWSSND
}
