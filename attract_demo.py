"""Source-scheduled Williams Defender instruction-page demo.

The 6809 AMODE1.SRC routines LEDRET/AMODE1..8/AMOD12..BMODE3 are
translated to frame-driven motion and explicit source object positions.
No ROM, MAME screenshot or recording is read by this module at runtime.

Reference AVI is used ONLY for external alignment checks; input timings
below are taken from the assembly NAPP instructions, not guessed speeds.
"""
from functools import lru_cache
from assets import PALETTE, SHIP_RIGHT, SHIP_LEFT, LASER_COLORS, MTERR
from inhabitants_art import LANDER, MUTANT, BAITER, BOMBER, POD, SWARMER, HUMAN
from render import Frame
from flight import Flight, Terrain, Laser, Fizzle
from rng import RandomSource
from williams_font import draw_text as draw_word
from effects import blocks, EnemyExplosion

# AMODE1: NAPP $E6, $A0, $15; AMODE4 executes once immediately,
# then 44 waits of 2 ticks (not 45 waits); $50, $60
LANDER_DOWN=0xE6
LANDER_UP=0xA0
LASER_TIME=0x15
RESCUE_TICKS=(0x2D-1)*2
SHIP_DESCEND=0x50
SHIP_RETURN=0x60
CATALOGUE_START=sum((LANDER_DOWN,LANDER_UP,LASER_TIME,RESCUE_TICKS,SHIP_DESCEND,SHIP_RETURN))
# AMOD12: $5F, AMOD10: $17, AMOD11: $20, BMODE2: $20
RISE_TICKS=0x5F
SHOT_TICKS=0x17
APPEAR_TICKS=0x20
TEXT_TICKS=0x20
CATALOGUE_ENTRY_TICKS=RISE_TICKS+SHOT_TICKS+APPEAR_TICKS+TEXT_TICKS

# AMODE1.SRC ENMYTB/XS/PICTS/TEXTAB. World coordinates are OX16 16-bit
# fixed-point packed columns; convert by source's >>5 and viewport crop.
# Y coordinates are the high byte of OY16; framebuffer viewport starts y=7.
ENEMIES=(
    ('LANDER', '150', LANDER[0][0], 5,8,0x0900,0x6000,0x1c,0x70,6),
    ('MUTANT', '150', MUTANT[0],5,8,0x1100,0x6000,0x3c,0x70,6),
    ('BAITER', '200', BAITER[0][0],6,4,0x1980,0x6200,0x5f,0x70,6),
    ('BOMBER','250', BOMBER[0][0],4,8,0x0960,0x9800,0x1c,0xa8,6),
    (' POD', '1000', POD[0],4,8,0x1160,0x9800,0x40,0xa8,0),
    ('SWARMER','150', SWARMER[0],3,4,0x19e0,0x9a00,0x5c,0xa8,8),
)

def screen_x(fixed):
    """Original 6809 $XXYY source fixed-point X -> hardware raster X."""
    return (int(fixed)&0xffff)>>5

def screen_y(fixed):
    return ((int(fixed)&0xffff)>>8)

def _signed16(v):
    v &= 65535
    return v - 65536 if v&0x8000 else v

@lru_cache(maxsize=1)
def star_history():
    """STINIT/STOUT/SBLNK 16-star native routine, with colour twinkles.

    Full boot RNG phase is not yet synchronized to MAME, so precise positions
    and colour phase remain approximate. This reproduces the moving/twinkling
    behaviour and prevents the previous frozen 27-star substitute pattern.
    """
    state=Flight()
    history=[]
    for tick in range(2440):
        state.tick=tick
        state.update_stars(0)
        stars=state.star_pixels()
        history.append(tuple(stars))
    return tuple(history)


def draw_stars(frame, tick):
    stars=star_history()[max(0,min(tick,len(star_history())-1))]
    for x,y,color in stars:
        # Original packed-column star writes: 1 nibble of the 2-pixel byte.
        # 8-colour STOUT code cycles the 3-bit shade via SBLNK.
        frame.pair(x*2, y, (color&7)<<4)


def ship_position(t):
    """AMODE3/AMODE5/AMODE7 movement in source OXV/OYV units."""
    t=max(0,int(t))
    x=0x0800; y=0x5000
    after_laser=LANDER_DOWN+LANDER_UP+LASER_TIME
    if t>after_laser:
        n=min(t-after_laser,RESCUE_TICKS)
        x += 0x40*n
        y += 0xd4*n
    rescue=after_laser+RESCUE_TICKS
    if t>rescue:
        n=min(t-rescue,SHIP_DESCEND)
        y += 0xc0*n
    turn=rescue+SHIP_DESCEND
    if t>turn:
        n=min(t-turn,SHIP_RETURN)
        x -= 0x40*n
        y -= 0x180*n
    return x, y


def lander_position(t):
    # AMODE1 changes the Lander's OYV to $FF50. AMODE2 creates LASRS
    # without touching that velocity; movement continues during its $15
    # wait, until AMODE3 destroys the Lander. Never freeze at laser start.
    if t < LANDER_DOWN:
        return 0x1da0, 0x4000 + 0xa0*max(0,t)
    n=max(0,t-LANDER_DOWN)
    return 0x1da0, 0x4000 + 0xa0*LANDER_DOWN - 0xb0*min(n,LANDER_UP+LASER_TIME)


def human_position(t):
    if t<LANDER_DOWN:return 0x1e00,0xdb00
    # AMODE1 sets the human to the same $FF50 velocity as the Lander.
    # It is stopped only by AMODE3 after the $15 LASRS interval.
    if t<LANDER_DOWN+LANDER_UP+LASER_TIME:
        return 0x1e00,0xdb00-0xb0*(t-LANDER_DOWN)
    a=t-(LANDER_DOWN+LANDER_UP+LASER_TIME)
    if a<RESCUE_TICKS:
        # AMODE4 adds 8 to Y-velocity immediately and on each two-tick repeat.
        # Accumulate in the same 8.8 fixed-point units as the original.
        velocity=0;dy=0
        for tick in range(a):
            if tick%2==0:velocity+=8
            dy+=velocity
        return 0x1e00,0xdb00-0xb0*(LANDER_UP+LASER_TIME)+dy
    if a<RESCUE_TICKS+SHIP_DESCEND:
        return 0x1e80,0xa2e0+0xc0*(a-RESCUE_TICKS)
    return 0x1e80,0xa2e0+0xc0*SHIP_DESCEND


def _attract_laser(f, ship_x, ship_y, active_ticks, preceding_ticks=0):
    """AMODE1.LASRS/LAS0-LAS4: render the original travelling laser.

    LASRS starts with LEAX $0704, and LAS0 executes *immediately* before
    NAPP 1. V19i used a continuous beam and skipped the first eight-pixel
    step, so the beam stopped eight pixels short of the arcade endpoint.
    Reuse the gameplay LASR native three-cursor writer (tip, FISS, erase).
    The fizzle table's RNG *phase* is not yet synchronized to MAME boot.
    """
    ticks=max(0,int(active_ticks))
    if not ticks:return
    start=screen_x(ship_x)+14
    y=screen_y(ship_y)+4
    laser=Laser(start,start,y,1)
    fizz=Fizzle()
    # FISX is shared across all LASRS shots in the 6809. Replay the
    # previous LAS0 table advances, instead of restarting the mask stream.
    for _ in range(preceding_ticks):fizz.take()
    for _ in range(ticks):
        if not laser.step(fizz):break
    for xx,mask in laser.cells.items():f.pair(xx,y,mask)


def _source_explosion(f, x_fixed, y_fixed, w, h, data, elapsed):
    """Source AMOD11/AMODE3: KILLOB -> GETOB -> XSVCT/EXST/EXPU.

    GETOB reuses the just-freed object, retaining its sprite descriptor,
    original OX16/OY16, and visual data for EXST. EXPU increases RSIZE by
    $00AA per update until $30. This reuses the native in-game EWRITE
    packed-pixel expansion, not particles or guessed artwork.
    """
    elapsed=int(elapsed)
    if not 0<=elapsed<=72:return
    ex=EnemyExplosion.start(x_fixed,screen_y(y_fixed),w,h,data,bgl=0)
    if ex is None:return
    ex.rsize=0x0100+0x00aa*elapsed
    if ex.size>0x30:return
    for xx,yy,b0,b1 in ex.blocks(0):
        f.pair(xx,yy,b0)
        f.pair(xx,yy+1,b1)
    # SAMEXAP7 DONE writes zero to the explosion's source center block.
    xx,yy=ex.center(0)
    if 0<=xx<=304 and 42<=yy<=255:
        f.pair(xx,yy,0)
        f.pair(xx,yy+1,0)


def _source_sprite(f,x_fixed,y_fixed,w,h,data,appear_age=None):
    x=screen_x(x_fixed); y=screen_y(y_fixed)
    if appear_age is not None and 0<=appear_age<46:
        # SAMEXAP7 starts at RSIZE=$AF and decreases $0100 per update.
        size=max(1,46-int(appear_age))
        for xx,yy,b0,b1 in blocks(x//2,y,w,h,data,size,True):
            f.pair(xx,yy,b0);f.pair(xx,yy+1,b1)
    else:
        f.packed(x&~1,y,w,h,data)


def draw_ship(f,t):
    x,y=ship_position(t)
    # AMODE7 uses PLBPIC while turning home, but AMODE8 restores PLAPIC
    # before all six enemy demonstrations. V19g never switched it back.
    turn=LANDER_DOWN+LANDER_UP+LASER_TIME+RESCUE_TICKS+SHIP_DESCEND
    reverse=turn<=t<CATALOGUE_START
    _source_sprite(f,x,y,8,6,SHIP_LEFT if reverse else SHIP_RIGHT)


def draw_first_scene(f,t):
    # AMODE1 original ship, humanoid, descending/abducting Lander.
    draw_ship(f,t)
    if t<LANDER_DOWN+LANDER_UP+LASER_TIME:
        x,y=lander_position(t)
        _source_sprite(f,x,y,5,8,LANDER[(t//15)%3][0], min(t,45))
    hx,hy=human_position(t)
    if t<LANDER_DOWN+LANDER_UP+LASER_TIME+RESCUE_TICKS+SHIP_DESCEND:
        _source_sprite(f,hx,hy,2,8,HUMAN[2][0])
    # LASRS runs its first LAS0 iteration immediately, then every tick.
    first_shot=LANDER_DOWN+LANDER_UP
    if first_shot<=t<first_shot+LASER_TIME:
        ship_x,ship_y=ship_position(t)
        _attract_laser(f,ship_x,ship_y,t-first_shot+1)
    # AMODE3: the Lander's killed object immediately becomes a real
    # expanding XSVCT explosion. It continues through the rescue sequence.
    hit_at=first_shot+LASER_TIME
    if hit_at<=t<=hit_at+72:
        hit_x,hit_y=lander_position(hit_at)
        _source_explosion(f,hit_x,hit_y,5,8,LANDER[(hit_at//15)%3][0],t-hit_at)
    # 500-point rescue is an actual game object; AMODE5/7 position it.
    rescuestart=LANDER_DOWN+LANDER_UP+LASER_TIME+RESCUE_TICKS
    if rescuestart<=t< CATALOGUE_START:
        if t<rescuestart+SHIP_DESCEND: xx,yy=0x1dff,0x9000
        else:xx,yy=0x1c00,0xe000
        draw_word(f,'500',screen_x(xx),screen_y(yy),1,spacing=2)


def draw_catalogue(f,t):
    # AMODE8 freezes the ship in place for all enemy demonstrations.
    draw_ship(f, CATALOGUE_START)
    for i,(name,score,graphic,w,h,xend,yend,textcol,textrow,indent) in enumerate(ENEMIES):
        age=t-CATALOGUE_START-i*CATALOGUE_ENTRY_TICKS
        if age<0:break
        if age<RISE_TICKS:
            # AMOD12 OX16=$1F00 OY16=$A000 OYV=$FF40
            x=0x1f00; y=0xa000-0xc0*age
            _source_sprite(f,x,y,w,h,graphic,age)
        elif age<RISE_TICKS+SHOT_TICKS:
            # The actor's OYV=$FF40 remains active throughout AMOD10's
            # $17-frame LASRS wait; AMOD11 destroys it only afterward.
            # Source position at shot tick n: $A000 - $00C0*(95+n).
            y=0xa000-0xc0*age
            _source_sprite(f,0x1f00,y,w,h,graphic)
            # LASRS/LAS0 runs once immediately; source fizzle and clearing
            # are shared with the native gameplay laser engine.
            n=age-RISE_TICKS
            ship_x,ship_y=ship_position(CATALOGUE_START)
            _attract_laser(f,ship_x,ship_y,n+1,
                           preceding_ticks=LASER_TIME+i*SHOT_TICKS)
        else:
            # AMOD11: KILLOB -> GETOB -> XSVCT. The freed enemy object
            # retains its rising OY16 and original OPICT for explosion.
            # This animation overlaps the table APVCT appearance below.
            after=age-(RISE_TICKS+SHOT_TICKS)
            hit_y=0xA000-0xC0*(RISE_TICKS+SHOT_TICKS)
            _source_explosion(f,0x1F00,hit_y,w,h,graphic,after)
            _source_sprite(f,xend,yend,w,h,graphic,after)
            # BMODE2 advances the message pointer after 32 ticks;
            # text writer needs another few frame times to complete.
            if after>=APPEAR_TICKS:
                lx=2*textcol; ly=textrow
                draw_word(f,name,lx,ly,1,spacing=2)
                draw_word(f,score,lx+2*indent,ly+10,1,spacing=2)


@lru_cache(maxsize=1)
def scanner_records():
    """SCNR/MT1 native 64-entry static miniature-terrain scan."""
    return tuple(Flight().scanner_records())


def draw_showcase(f,seconds,palette):
    t=max(0,round(seconds*(3125/52)))
    palette[5]=0x81
    palette[7]=0x17
    # LEDRET calls BORDER/SCNR: reuse exactly the gameplay scanner geometry.
    # Hardware Y=$07 top and $28/$29 bottom; viewport cropping subtracts 7.
    # V19g used Y=0,34, which hid the top border and raised the bottom 6px.
    f.hline(0,312,40,5)
    f.hline(0,312,41,5)
    f.hline(94,226,7,5)
    for x in (94,95,224,225): f.vline(x,8,40,5)
    # SCNR/MT1: 64 original three-byte scanner-landscape records.
    # The v19f version used a fabricated flat green zig-zag here.
    for i,(yy,b0,b1) in enumerate(scanner_records()):
        f.pair(96+2*i,yy,b0)
        f.pair(96+2*i,yy+1,b1)
    # Reuse normal render.SCNR player marker position and lower frame rails.
    f.hline(152,168,7,9)
    f.hline(152,168,8,9)
    f.hline(152,168,40,9)
    f.hline(152,168,41,9)
    for y in (9,10,37,38):
        f.pixel(152,y,9)
        f.pixel(167,y,9)
    # TEXTAB+0 SCANV, original COLR process cycles every two frames.
    palette[1]=LASER_COLORS[(t//2+18)%len(LASER_COLORS)]
    # TEXTAB SCANV writes at $4330 ($43 packed columns, raster row $30).
    draw_word(f,'SCANNER',0x43*2,0x30,1,spacing=2)
    # SCINIT initializes BGL=0. The -2-pixel renderer alignment below
    # reproduces the sampled MAME terrain (290/292 columns at 2400).
    landscape=Terrain(0xffc0).columns(0xffc0)
    for i,(ya,yb) in enumerate(landscape):
        f.pixel(i*2,ya,7);f.pixel(i*2+1,yb,7)
    draw_stars(f,t)
    if t<CATALOGUE_START:draw_first_scene(f,t)
    else:draw_catalogue(f,t)
    return f
