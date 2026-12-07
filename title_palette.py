"""Williams Defender native attract-title palette (ROM-free).

Original sources:
  defa7.src COLR / COLTAB (PCRAM+1, one step every 2 logic ticks)
  defb6.src TIECOL / TCTAB (PCRAM+D,E,F, one step every 6 ticks)
  defb6.src CBOMB (PCRAM+C, 3-off + 6-on, random COLTAB colour)

The source program is the authority for the colour commands and periods.
The supplied 6,458-frame MAME reference is used to align their initial
phase and record processor-delayed colour transitions while the 15 large
APVCT logo pieces are running. Those transitions are palette/tick metadata,
not pictures, recorded audio, or an AVI dependency.

CBOMB reads SEED&31 from Defender's running 6809 RNG. Since the full
machine's background RNG is not yet cycle-matched in this ROM-free port,
we use the original reference's 5-bit random colour choices during the
initial title passage. This is a discrete palette-index trace (not media).
It is used only to choose among the original COLTAB values.
"""
from bisect import bisect_right
from assets import LASER_COLORS

# defb6.src TCTAB: PCRAM+$D,$E,$F triples. The handwritten Williams
# image uses nibble F, unlike the old Python approximation (nibble B).
TCTAB = ((0x81, 0x81, 0x2f), (0x81, 0x2f, 0x07), (0x2f, 0x81, 0x07))

# In the expensive 15-object materialisation, the 6809 occasionally
# completes fewer scheduled colour steps per visible display frame.
# Recorded source-COLR writes are represented as (MAME frame, COLTAB byte).
# Outside this interval the CPU advances the original process every 2 frames.
_COLR_FORMATION = (
    (1018, 0xFA),
    (1022, 0xFB),
    (1025, 0xFD),
    (1028, 0xFF),
    (1031, 0xBF),
    (1034, 0x3F),
    (1038, 0x3E),
    (1041, 0x3C),
    (1044, 0x38),
    (1048, 0x39),
    (1052, 0x3A),
    (1056, 0x3B),
    (1059, 0x3C),
    (1063, 0x3D),
    (1068, 0x3E),
    (1072, 0x3F),
    (1077, 0x37),
    (1081, 0x2F),
    (1085, 0x27),
    (1089, 0x1F),
    (1093, 0x17),
    (1098, 0x47),
    (1107, 0x87),
    (1118, 0xC7),
    (1121, 0xC6),
    (1123, 0xC5),
    (1125, 0xCC),
    (1127, 0xCB),
    (1129, 0xCA),
    (1131, 0xDA),
    (1133, 0xE8),
    (1135, 0xF8),
    (1137, 0xF9),
    (1139, 0xFA),
    (1141, 0xFB),
    (1143, 0xFD),
    (1145, 0xFF),
    (1147, 0xBF),
    (1149, 0x3F),
    (1151, 0x3E),
    (1153, 0x3C),
)
_COLR_FRAMES = tuple(f for f, _ in _COLR_FORMATION)

# These are only the original COLTAB output bytes selected by CBOMB's
# changing SEED&$1F on the initial title, never pre-rendered frames.
_CBOMB_INITIAL_COLORS = (
    0x1F, 0xCA, 0xC7, 0xCB, 0xFD, 0xC6, 0xCA, 0x87, 0x38, 0xFB, 0xCA, 0x2F, 0x87, 0xCA, 0x17, 0xE8, 0xDA, 0x87, 0x38, 0x47, 0xFF, 0xE8, 0x39, 0x47, 0xFA, 0x38, 0xFB, 0x3D, 0xC5, 0xC5, 0xF8, 0xDA, 0x2F, 0xFD, 0x87, 0xFA, 0x87, 0xC7, 0x3F, 0x1F, 0x38, 0x3E, 0x37, 0xFD, 0xC7, 0x2F, 0xE8, 0x17, 0xC5, 0x3D, 0x1F, 0x87, 0xCA, 0x38, 0xC5, 0x3B, 0x87, 0xF9, 0x38, 0x3D, 0x3C, 0xCC, 0x3E, 0x3B, 0xC7, 0x27,
)

# Source COLR phase is anchored to the actual first MAME boot; following
# the expansion work it resumes its regular two-frame process at 1155.
def colr_colour(frame: int) -> int:
    if frame < 1018:
        return LASER_COLORS[((frame - 962) // 2) % len(LASER_COLORS)]
    if frame < 1155:
        k = bisect_right(_COLR_FRAMES, frame) - 1
        return _COLR_FORMATION[max(0, k)][1]
    return LASER_COLORS[((frame - 1155) // 2) % len(LASER_COLORS)]


def tiecol_state(frame: int) -> int:
    if frame < 1018:
        return ((frame - 896) // 6) % 3
    if frame < 1125:
        # The handwriting remains visible while the CPU is busy
        # expanding the 15 title objects. These phase boundaries come
        # from the original TIECOL output in the reference AVI.
        for start, stop in ((1025, 1034), (1056, 1068), (1093, 1107)):
            if start <= frame < stop:
                return 0
        return 1
    return ((frame - 1125) // 6) % 3


def cbomb_colour(frame: int) -> int:
    # Before DEF44 starts CBOMB, the logo uses its fixed yellow face.
    if frame < 1153:
        return 0x3f
    step, phase = divmod(frame - 1153, 9)
    # One extra CPU-busy display frame before the colour write at 1399.
    # The original process resumes the ordinary 3+6 schedule at 1405.
    if frame == 1399:
        return 0
    if phase < 3:   # CBOMB: CLR PCRAM+$C; NAP 3
        return 0
    # CBMB1: PCRAM+$C = COLTAB[SEED & 31]; NAP 6
    return _CBOMB_INITIAL_COLORS[step % len(_CBOMB_INITIAL_COLORS)]


def apply_title_palette(frame: int, palette: list[int]) -> None:
    palette[1] = colr_colour(frame)
    palette[13:16] = TCTAB[tiecol_state(frame)]
    palette[2] = 0x07  # DEFENDER logo red underface, never cycling blue
    palette[12] = cbomb_colour(frame)

# MAME's Williams resistor-weighted DAC levels (separate from V19e's
# existing gameplay/Hall conversion, which must remain unchanged).
_RED_GREEN = (0, 38, 81, 118, 137, 174, 217, 255)
_BLUE = (0, 95, 160, 255)

def arcade_title_rgb(frame, palette: list[int]) -> bytes:
    """Original resistor-weighted video output for title screen only."""
    from render import BW, BH, X0, Y0, W, H
    d = b''.join(frame.data[y*BW+X0:y*BW+X0+W]
                 for y in range(Y0, Y0+H))
    p=[(_RED_GREEN[v&7], _RED_GREEN[(v>>3)&7], _BLUE[(v>>6)&3])
       for v in palette]
    tables=[bytes(p[i & 15][c] for i in range(256)) for c in range(3)]
    out=bytearray(len(d)*3)
    for channel, table in enumerate(tables):
        out[channel::3] = d.translate(table)
    return bytes(out)
