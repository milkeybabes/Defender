"""The original 15-object DEFENDER logo materialization, without ROMs or video.

Source:
  amode1.src DEFEND/DEF1/DEF2/DEF50
  samexap7.src APST/EXPU4/EWRITE

Each of the 15 objects has descriptor $040C (4 packed columns by 12
raster bytes), copied from every OTHER 4*12 chunk of the 60*24 title
bitmap. DEFEND starts the objects at OX16=$0C00 and increments by $0100,
then EWRITE spreads their existing 2x2 pixels apart with decreasing gaps.
DEF50 copies the whole original 60*24 logo to $3090 when complete.

The countdown and per-object raster progress are calibrated to the supplied
MAME AVI's frames 1018-1110 (source-driven shapes; reference-driven timing only).
No AVI frames or recorded audio are loaded by the Python application.
"""
from bisect import bisect_right
from effects import blocks
from title_intro import logo_bytes

# Display-space frame number in the user's original MAME attract recording.
# The first 6809 APVCT expansion draw is observed at frame 1018; DEF50's
# complete-title copy first appears at frame 1110. This table records only
# changes in 6808/6809 update cadence (not image pixel data).
APPEAR_FIRST_FRAME = 1018
APPEAR_COMPLETE_FRAME = 1110

# Observed frame offsets of the APVCT size steps, 46 down to 1; derived by
# matching *native EWRITE-rendered source blocks* to the original AVI, not
# by storing screenshots or using an arbitrary dissolve/scale animation.
APVCT_STEP_OFFSETS = (
    0, 2, 4, 5, 7, 8, 9, 12, 13, 15, 16, 18, 20, 22, 23, 25,
    26, 29, 30, 32, 34, 35, 38, 40, 41, 43, 45, 48, 50, 52,
    54, 56, 59, 61, 63, 65, 67, 70, 72, 74, 76, 78, 81, 82,
    85, 87,
)

def appear_size(frame_number):
    """48-state source RSIZE: $AF initial, $AE...$80; 1-based gap."""
    age=frame_number-APPEAR_FIRST_FRAME
    if age<0 or frame_number>=APPEAR_COMPLETE_FRAME:
        return None
    return max(1,46-(bisect_right(APVCT_STEP_OFFSETS,age)-1))


# APST/EXPU processes the 15 appearance slots in address order, not as
# one atomic screen-wide effect.  The first displayed MAME frame (1018)
# contains the first EIGHT materialized components; the rest are not yet
# visible.  Subsequent reference frames were captured while the EWRITE
# routine was part-way through updating the slots, so early frames contain
# a *prefix* at the next expansion size and a suffix at the previous size.
# The sparse prefix table below is measured against the user's original AVI
# for the first 18 frames only. All sprite bytes and geometry still come
# from the actual AMODE1 / SAMEXAP7 source; no MAME video is shipped.
# Values are (new component size, old component size, count of updated
# slots from the beginning of the original 15-slot object list).  The first
# frame has no old components -- those objects haven't been drawn yet.
EARLY_OBJECT_PROGRESS = {
    1018: (46, None, 8),
    1019: (45, 46, 5),
    1021: (44, 45, 4),
    1023: (43, 44, 12),
    1024: (42, 43, 7),
    1025: (41, 42, 2),
    1026: (41, 42, 12),
    1027: (40, 41, 7),
    1029: (39, 40, 5),
    1031: (38, 39, 9),
    1032: (37, 38, 5),
    1035: (35, 36, 4),
}

def formation_component_sizes(frame_number):
    """Per-object expansion size, in the original process-list order.

    None means that this APST component has not yet been rendered.
    """
    size = appear_size(frame_number)
    if size is None:
        return ()
    if frame_number in EARLY_OBJECT_PROGRESS:
        new, old, count = EARLY_OBJECT_PROGRESS[frame_number]
        return (new,) * count + (old,) * (15-count)
    return (size,) * 15

def draw_formation(frame, frame_number):
    """Draw the fifteen real source objects, then the DEF50 full-title copy.

    The logo's final location differs from the object's original appearance
    location by design: animation OX16 starts at $0C00 (not screen $3090),
    OY16 at $9800; the expansion renderer multiplies OX16 by 4 to get the
    packed video address, and EWRITE spaces apart the original 2x2 bytes.
    """
    if frame_number < APPEAR_FIRST_FRAME:
        return 'pending'
    data=logo_bytes()
    size=appear_size(frame_number)
    if size is None:
        # Original AMODE1.DEF50 whole-logo restore after 46 process ticks.
        for b in range(15):
            frame.packed(96+b*8,144,4,24,data[b*96:(b+1)*96])
        return 'complete'
    # AMODE1.DEF1: each descriptor $040C; advance data pointer by 4*24
    # but draw 4*12 source bytes per (initial) component using EWRITE.
    for b, component_size in enumerate(formation_component_sizes(frame_number)):
        if component_size is None:
            continue
        image=data[b*96:b*96+48]
        packed_video_x = 4*(0x0c+b)
        for x,y,b0,b1 in blocks(packed_video_x,0x98,4,12,image,component_size,True):
            frame.pair(x,y,b0)
            frame.pair(x,y+1,b1)
    return 'expanding'
