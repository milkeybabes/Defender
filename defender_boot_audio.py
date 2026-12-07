"""Defender power-on/intro sound using the proven Robotron VARI synthesis.

Defender VSNDRM1 QUASAR ($C0) and Robotron VSNDRM3 boot ($3F)
share the same original nine-byte VARI vector. This implementation ports
Robotron's working ``williams_audio.vari`` routine *unchanged* in behavior,
while reading the vector directly from Defender's own sound tables.
No sound ROMs or recordings are required at runtime.
"""
from functools import lru_cache
from williams_6808_core import DAC, RATE, VARS, count8

BOOT_VECTOR_INDEX = 2  # Defender QUASAR; same vector as Robotron $3F


def robotron_vari(d, index):
    """Direct port of final Robotron williams_audio.vari (VSNDRM3)."""
    lo, hi, ld, hd, end, sh, sl, mod, amp = VARS[index]
    d.write(amp, 12)
    for _ in range(256):
        lc, hc = lo, hi
        for _ in range(256):
            remaining = (sh << 8) | sl or 65536
            while remaining:
                for period in (lc, hc):
                    d.write(d.value ^ 255, 13)
                    n = min(remaining, count8(period))
                    d.hold(n * 14)
                    remaining -= n
                    if not remaining:
                        break
            if not d.value & 128:
                d.write(d.value ^ 255, 8)
            lc = (lc + ld) & 255
            hc = (hc + hd) & 255
            d.hold(38)
            if hc == end:
                break
        if not mod:
            return
        lo = (lo + mod) & 255
        if not lo:
            return


@lru_cache(maxsize=1)
def boot_pcm():
    d = DAC(rate=RATE)
    robotron_vari(d, BOOT_VECTOR_INDEX)
    # Robotron synthesize() applies this same 30-cycle terminal hold.
    d.hold(30)
    return d.pcm().tobytes()
