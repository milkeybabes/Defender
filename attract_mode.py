"""Williams Defender Red-label attract presentation (native Python).

Sources: amode1.src LOGO/LGOTAB, DEFNNN, HALDIS, LEDRET,
AMODE1...AMOD13; supplied 292x240 MAME attract AVI for sequence order.
The drawing commands and game sprite data are native source translations;
no MAME frames, ROMs, or recorded WAV files are used by the program.
"""
from functools import lru_cache
from render import Frame, W, H
from assets import PALETTE, SHIP_RIGHT, SHIP_LEFT, LASER_COLORS
from inhabitants_art import LANDER, MUTANT, BAITER, BOMBER, POD, SWARMER, HUMAN
from title_intro import logo_bytes
from title_palette import apply_title_palette, arcade_title_rgb
from williams_font import draw_text as text, draw_center as center

FPS=3125/52
BOOT=round(11.0*FPS)
TITLE_TICKS=round(28.0*FPS)+22
DEMO_TICKS=round(38.4*FPS)
CYCLE=TITLE_TICKS+DEMO_TICKS

# Exact original amode1.src LGOTAB table (351 bytes, including HYPERC/QUIT).
# V19a omitted 16 bytes in the tail of the handwritten 'Williams' strokes.
LGOTAB=bytes.fromhex('''
FE 74 40 11 11 85 81 81 81 88 82 82 22 24 22 42
24 24 24 44 24 44 49 44 94 41 88 14 41 88 14 41
88 94 41 88 94 49 88 14 98 58 94 98 18 94 46 66
62 42 42 42 42 25 24 24 68 24 24 24 26 11 18 18
58 18 58 81 44 98 81 44 98 81 44 98 14 94 94 16
22 24 24 A4 24 A4 24 24 24 24 24 FE 81 4A 42 42
42 42 44 99 99 41 88 14 41 88 14 46 24 24 24 24
24 24 A4 24 24 A4 22 42 4A 42 42 44 99 19 91 19
91 91 81 81 41 81 49 46 42 42 42 42 42 42 24 22
42 62 62 42 24 49 19 91 91 91 91 91 85 88 14 94
14 24 24 24 24 24 24 A4 24 24 41 81 81 18 18 94
41 88 14 14 24 42 24 24 24 24 24 24 24 44 98 18
18 18 58 89 44 18 85 14 24 14 24 A4 24 24 24 A4
24 28 24 44 18 19 19 81 41 81 14 24 24 24 24 22
42 42 64 41 85 81 81 18 19 41 89 44 42 22 42 24
24 24 24 24 44 18 14 98 11 81 81 41 89 44 42 22
42 24 24 24 24 24 44 18 94 41 88 89 44 49 88 14
41 88 14 14 24 24 24 26 62 66 26 24 18 91 91 19
18 14 18 14 14 24 14 2A 45 24 68 88 24 44 42 18
A8 82 44 A8 22 20 FE 87 40 44 11 88 24 FE 9A 3F
44 11 88 24 FE C1 3F 44 44 44 11 11 11 11 88 88
88 22 22 22 20 FE C3 45 22 22 44 11 81 50 FD
''')


# amode1.src CPRTAB: packed column-pairs for the original raster-written
# "COPYRIGHT (C)(P) 1980" artwork, not a substituted modern font.
CPRTAB=bytes.fromhex("""
3E 41 41 22 00 3E 41 41
3E 00 7F 09 09 06 00 03
04 78 04 03 00 7F 09 19
66 00 41 7F 41 00 3E 41
49 3A 00 7F 08 08 7F 00
01 01 7F 01 01 00 1C 22
5D 63 55 22 1C 22 7F 4B
45 22 1C 00 00 00 42 7F
40 00 26 49 49 3E 00 36
49 49 36 00 3E 41 41 3E
""")

def copyright_bitmap(f):
    # AMODE1.SRC COPYRIGHT: CPR1..CPR4, eight rows for each pair
    # of bitplane bytes. Source destination is $3BD0.
    for col in range(0,len(CPRTAB),2):
        a,b=CPRTAB[col:col+2]
        for row in range(8):
            z=(0x10 if a&(1<<row) else 0)|(0x01 if b&(1<<row) else 0)
            f.pair(2*0x3B+col,0xD0+row,z)

@lru_cache(maxsize=1)
def handwritten_points():
    """Decode Williams' own stroke commands (AMODE1 LOGO3..LOGO9)."""
    x=y=0; i=0;pts=[]
    while i<len(LGOTAB):
        v=LGOTAB[i];i+=1
        if v==0xfd:break
        if v==0xfe:
            x=LGOTAB[i];y=LGOTAB[i+1];i+=2;continue
        # The LOGO3->LOGO7 loop shifts the same byte twice, four bits at
        # a time. The second nibble is another plotted step. The original
        # routine branches on STA TEMPA / BNE LOGO3 until A becomes zero.
        while v:
            if v&0x80:x=(x-1)&255
            if v&0x40:x=(x+1)&255
            if v&0x20:y=(y-1)&255
            if v&0x10:y=(y+1)&255
            pts.append((x,y))
            v=(v<<4)&255
    return tuple(pts)

def logo(f,seconds,palette):
    # LGOTAB hand-written Williams pen strokes, gradually appearing as
    # in the MAME attract sequence, then cycling through arcade colours.
    pts=handwritten_points()
    exposed=max(0,min(len(pts),int((seconds-0.5)*len(pts)/4.4)))
    # LOGO8/LOGO9 draw nibble F, cycled by the genuine TIECOL process.
    for x,y in pts[:exposed]:f.pixel(x,y,15)
    # amode1.src PRES1, LDX #$3258 + mess0.src ELEC.
    # Cursor values are packed-byte X addresses: $32 -> raster x=100.
    # ELEC has two RLF (10 scanlines each) then HMC,12 (12 packed bytes).
    # Its normal CHARSP of 1 also means one *packed* byte (2 raster pixels).
    if seconds>=5:
        text(f,'ELECTRONICS INC.',0x32*2,0x58,1,spacing=2)
    if seconds>=6:
        text(f,'PRESENTS',(0x32+12)*2,0x58+2*10,1,spacing=2)
    # AMODE1 DEFEND/DEF1 and SAMEXAP7 APST/EXPU4/EWRITE: the original
    # 15 separately expanded raster objects run across MAME frames 1018-1109.
    # Afterward DEF50 restores the complete source-derived title bitmap.
    from defender_logo_appear import APPEAR_FIRST_FRAME, draw_formation
    video_frame=BOOT+round(seconds*FPS)
    if video_frame>=APPEAR_FIRST_FRAME:
        draw_formation(f, video_frame)
    if seconds>=8.7:
        copyright_bitmap(f)
    # Independently scheduled COLR, TIECOL, and CBOMB state, in the
    # original Williams palette registers. Never applied to Hall of Fame.
    apply_title_palette(video_frame, palette)

def hall(f, seconds, palette, scores=None):
    """Original HALDIS/HALLD/HALEN layout, in Williams packed-video addresses.

    amode1.src uses $XXYY, where XX is a *packed* pair-of-pixels
    column and YY is a hardware raster row. Frame performs the final
    $0C,$07 viewport crop. No font substitutions or freehand centering.
    """
    data = logo_bytes()
    for column in range(15):
        f.packed(96 + column * 8, 56, 4, 24,
                 data[column * 96:(column + 1) * 96])

    # HALDIS hardcodes logo yellow ($3F) while its red side-face remains
    # $07. Only PCRAM+1 is cycled by the independent COLR process.
    palette[2] = 0x07
    palette[12] = 0x3F
    # Phase follows the MAME reference's HALDIS entry into COLR;
    # COLTAB advances once per 2 logic frames. Preserve the original
    # Williams colour order without altering the fixed title colours.
    palette[1] = LASER_COLORS[(int(seconds * FPS) // 2 + 25) % len(LASER_COLORS)]

    # HALLDV, drawn from ($38,$54); its RTC command moves the cursor
    # to ($22,$68), and RLF has an original 10-raster-row line spacing.
    # One original CHARSP packed column amounts to two raster pixels.
    text(f, 'HALL OF FAME', 0x38 * 2, 0x54, 1, spacing=2)
    text(f, 'TODAYS', 0x22 * 2, 0x68, 1, spacing=2)
    text(f, 'ALL TIME', (0x22 + 0x3E) * 2, 0x68, 1, spacing=2)
    text(f, 'GREATEST', (0x22 - 4) * 2, 0x68 + 10, 1, spacing=2)
    text(f, 'GREATEST', (0x22 + 0x3D) * 2, 0x68 + 10, 1, spacing=2)

    # HALD1 stores the literal $1111 to $1E7B+offset, producing two
    # 2-raster-high underlines, not glyphs from the character ROM.
    for col0, col1 in ((0x1E, 0x3C), (0x5F, 0x7D)):
        for packed_col in range(col0, col1 + 1):
            for row in (0x7B, 0x7C):
                f.pair(packed_col * 2, row, 0x11)

    # Sample CMOS content of the supplied freshly initialized MAME AVI.
    # Maintain it in native tuples so score data can later come from a
    # persistent, native high-score table without changing HALDT layout.
    from high_scores import DEFAULT_SCORES
    rows = scores if scores is not None else DEFAULT_SCORES
    # HALDT: SPOINT $1886 and $5986; three independently placed words:
    # rank, HMT+5 initials, HMT+$13 score; next row is +10 raster rows.
    if scores is None:
        tables = (rows, rows)
    else:
        tables = scores  # distinct Today's and All-Time tables
    for base_x, table in zip((0x18, 0x59), tables):
        for i, (initials, value) in enumerate(table):
            yy = 0x86 + 10 * i
            text(f, str(i + 1), 2 * base_x, yy, 1, spacing=2)
            text(f, initials, 2 * (base_x + 5), yy, 1, spacing=2)
            # Williams substitutes ASCII '@' (3 packed blank columns) for
            # suppressed leading zeroes, not a normal 1-column space.
            digits = str(value)
            text(f, digits, 2 * (base_x + 0x13) + (6 - len(digits)) * 8,
                 yy, 1, spacing=2)

def showcase(f, seconds, palette):
    """AMODE1/AMOD12 scripted source translation (see attract_demo.py)."""
    from attract_demo import draw_showcase
    return draw_showcase(f, seconds, palette)

def phase(tick):
    if tick<BOOT:return 'boot',(tick/FPS)
    k=(tick-BOOT)%CYCLE
    if k<TITLE_TICKS:
        seconds=k/FPS
        if seconds>=18:return 'hall',seconds-18
        return 'logo',seconds
    return 'demo',(k-TITLE_TICKS)/FPS

def attract_rgb(tick,credits=None,high_scores=None):
    kind,sec=phase(tick)
    f=Frame();p=list(PALETTE)
    p[5]=0x81
    p[12]=0x3f
    if kind=='boot':
        if sec>=3.5:
            center(f,'INITIAL TESTS INDICATE',100,8)
            center(f,'UNIT OK',129,8)
            p[8]=0x38
    elif kind=='logo':
        logo(f,sec,p)
        if credits is not None and credits > 0:
            text(f,f'CREDITS: {credits}',82,229,1,spacing=2)
        return arcade_title_rgb(f,p)
    elif kind=='hall':hall(f,sec,p,scores=(high_scores.today,high_scores.all_time) if high_scores is not None else None)
    else:showcase(f,sec,p)
    if credits is not None and credits > 0 and kind != 'boot':
        text(f,f'CREDITS: {credits}',82,229,1,spacing=2)
    return f.rgb(p)
