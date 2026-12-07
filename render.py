"""Software renderer in palette indices; pygame is only presentation.
Hardware address $XXYY = packed column XX, raster row YY.
"""
from assets import *
from effects import blocks,GLOW,GLOW_TICKS,FLASH_TICKS
W,H=292,240
X0,Y0=12,7
BW,BH=312,256

def rgb(v):return ((v&7)*255//7,((v>>3)&7)*255//7,((v>>6)&3)*85)

class Frame:
    def __init__(self): self.data=bytearray(BW*BH)
    def pixel(self,x,y,c):
        if 0<=x<BW and 0<=y<BH:self.data[y*BW+x]=c
    def pair(self,x,y,v):
        self.pixel(x,y,v>>4);self.pixel(x+1,y,v&15)
    def hline(self,x1,x2,y,c):
        for x in range(max(0,x1),min(BW,x2)):self.pixel(x,y,c)
    def vline(self,x,y1,y2,c):
        for y in range(y1,y2):self.pixel(x,y,c)
    def packed(self,x,y,w,h,data):
        for col in range(w):
            for row in range(h):
                b=data[col*h+row]
                # ON86/ON28/ON58/ON64 and CWRIT copy whole bytes;
                # zero nibbles overwrite the underlying raster too.
                self.pair(x+2*col,y+row,b)
    def clear_rect(self,x,y,w,h):
        for yy in range(max(42,y),min(BH,y+h)):
            for xx in range(max(0,x),min(BW,x+w)):self.pixel(xx,yy,0)
    def rgb(self,palette):
        d=b''.join(self.data[y*BW+X0:y*BW+X0+W] for y in range(Y0,Y0+H))
        p=[rgb(v) for v in palette];tables=[bytes([p[i%16][j] for i in range(256)]) for j in range(3)]
        out=bytearray(len(d)*3)
        for j,t in enumerate(tables):out[j::3]=d.translate(t)
        return bytes(out)

def score(f,x,y,s,tick=0):
    """DEFB6 P250/P500: original 6x6 packed graphics, no invented phase.

    ON66 renders the alternate odd-aligned bytes when the X pixel is odd.
    Each nonzero nibble is a colour-RAM index, not a baked RGB colour.
    """
    value=int(s)
    if value==500:
        even,odd=AWARD_500_EVEN,AWARD_500_ODD
    elif value==250:
        even,odd=AWARD_250_EVEN,AWARD_250_ODD
    else:
        raise ValueError('Only original 250/500 rescue awards use P250/P500')
    f.packed(x&~1,y,6,6,odd if x&1 else even)

def player_explosion_framebuffer(f, explosion):
    """BLK71 PLEX PX2/PX6: persistent erased cells, then new packed pixels.

    Unlike a reconstructed terrain layer, this models the direct writes into
    Williams packed framebuffer RAM, preserving the terrain pixels destroyed
    by old particle-address clears through the remainder of PDEATH.
    """
    for col,yy in explosion.erased:
        xx=col*2
        f.pair(xx,yy,0);f.pair(xx,yy+1,0)
        f.pair(xx+2,yy,0);f.pair(xx+2,yy+1,0)
    for xx,yy,b0,b1,c0,c1 in explosion.packed_pieces():
        f.pair(xx,yy,b0);f.pair(xx,yy+1,b1)
        if c0 is not None:
            f.pair(xx+2,yy,c0);f.pair(xx+2,yy+1,c1)

def draw_hud(f,score_value,lives,bombs,death=False,show_score=True,player=1):
    """PHR6 HUD addresses, SCRTRN, LDISP and SBDISP. Lives includes active ship."""
    x=30 if player==1 else 226
    bx=82 if player==1 else 278
    spare=max(0,lives-(0 if death else 1))
    for i in range(min(5,spare)):
        f.packed(x+12*i,20,5,4,MINI_SHIP)
    for i in range(min(3,max(0,bombs))):
        f.packed(bx,27+4*i,3,3,SMART_BOMB)
    if show_score:
        digits=str(score_value%1000000).zfill(6)
        first=0
        while first<4 and digits[first]=='0':first+=1
        for i in range(first,6):
            f.packed(x+8*i,28,3,8,SCORE_DIGITS[int(digits[i])])

def bonus_text(f,x,y,text):
    for c in text:
        data=SCORE_DIGITS[int(c)] if c.isdigit() else BONUS_LETTERS.get(c)
        if data:f.packed(x,y,len(data)//8,8,data);x+=len(data)//4+2
        else:x+=8

def draw(s,thrust=False,player=1,other_world=None,credits=None,player_prompt=False):
    f=Frame();p=PALETTE.copy();p[1]=LASER_COLORS[(s.tick//2)%len(LASER_COLORS)]
    p[5]=(0,0x81,0x28,0x07,0x16,0x2f,0x84,0x15)[getattr(s,"wave",1)&7]
    death=getattr(s,"death",0);age=getattr(s,"death_age",0)
    p[0]=getattr(s,"terrain_flash",0)
    waiting=getattr(s,'respawn_wait',0)
    hyper=getattr(s,'hyper_age',0);bomb=getattr(s,'bomb_flash_ticks',0)
    if bomb in (8,7,4,3):p[0]^=255
    if death and GLOW_TICKS<=age<GLOW_TICKS+FLASH_TICKS:p[0]=0xff
    ties=((0x81,0x81,0x2f),(0x81,0x2f,7),(0x2f,0x81,7))
    p[13],p[14],p[15]=ties[(s.tick//6)%3]
    # scanner border (BORDER, SCNR). BGL-centered mini landscape moves at 1/16 scale.
    f.hline(0,312,40,5);f.hline(0,312,41,5)
    f.hline(94,226,7,5)
    for x in (94,95,224,225):f.vline(x,8,40,5)
    for i,(y,b0,b1) in enumerate(s.scanner_records() if getattr(s,'planet',True) and not waiting else []):
        f.pair(96+i*2,y,b0);f.pair(96+i*2,y+1,b1)
    f.hline(152,168,7,9);f.hline(152,168,8,9)
    f.hline(152,168,40,9);f.hline(152,168,41,9)
    # Short inner white marker ends from SCNR MTX.
    for y in (9,10,37,38):f.pixel(152,y,9);f.pixel(167,y,9)
    # SCNR player '+' follows ship's visible X within fixed scanner view.
    sx=150+((s.plax16>>8)>>4)*2;sy=7+(s.screen_y>>3)
    if not waiting:f.vline(sx,sy,sy+3,9);f.hline(sx-1,sx+2,sy+1,9)
    value=getattr(s,'score',0)
    # FLPUP blanks the score for eight ticks, then displays it for twelve until scoring.
    show_score=bool(value or death or s.tick==0 or s.tick%20>=8 or not hasattr(s,'score'))
    if other_world is not None:
        # In two-player games the cabinet retains both side panels.  The
        # inactive player has their own score, spare ships and smart bombs.
        sides = (s,other_world) if player == 1 else (other_world,s)
        for index,world in enumerate(sides,1):
            is_active = index == player
            draw_hud(f,getattr(world,'score',0),getattr(world,'lives',3),
                     getattr(world,'bombs',3),bool(getattr(world,'death',0)),
                     show_score if is_active else True,player=index)
    else:
        draw_hud(f,value,getattr(s,'lives',3),getattr(s,'bombs',3),bool(death),show_score,player=player)
    # DEFA7 PLSTR3/PLS00 and normal gameplay do not start AMODE1 CREDS.
    # Retain the credits parameter for caller compatibility, but deliberately
    # never paint credit text inside a running game's framebuffer.
    if player_prompt:
        # DEFA7 PLSTR3 -> PLS00: MESS at $3C80, source PLYR1/PLYR2
        # expands into "PLAYER ONE" / "PLAYER TWO" (MESS0.SRC).
        from williams_font import draw_text
        draw_text(f, 'PLAYER ONE' if player == 1 else 'PLAYER TWO', 120, 128, 1)
        # The source gameplay prompt does not start AMODE1 CREDS.
        return f.rgb(p)
    if waiting:
        return f.rgb(p)
    if getattr(s,'bonus_age',0):
        from inhabitants_art import HUMAN
        bonus_text(f,112,80,f'ATTACK WAVE {s.wave}')
        bonus_text(f,122,96,'COMPLETED')
        bonus_text(f,120,144,f'BONUS X {min(s.wave,5)}')
        for i in range(s.bonus_shown):f.packed(120+i*8,160,2,8,HUMAN[2][0])
        return f.rgb(p)
    # STOUT copies a packed byte with one selected nibble; even a black
    # star clears both pixels. SBLNK erases a relocated star immediately.
    for col,y,c in s.star_pixels():f.pair(2*col,y,(c<<4) if s.bgl&0x40 else c)
    if s.star_erase is not None:
        col,y=s.star_erase;f.pair(2*col,y,0)
    # Two cached packed-pixel heights per column, no interpolation.
    for i,(ya,yb) in enumerate(s.terrain.columns(s.bgl) if getattr(s,'planet',True) else []):
        f.pixel(i*2,ya,7);f.pixel(i*2+1,yb,7)
    # BGOUT precedes the lower-raster OPROC/PRDISP writes. Recreate
    # the destructive old-rectangle erase on the reconstructed frame.
    # This is a frame-level approximation, not cycle-exact raster ordering.
    if not death:
        for rect in getattr(s,'old_actor_rects',[]):f.clear_rect(*rect)
        rect=getattr(s,'old_ship_rect',None)
        if rect:f.clear_rect(*rect)
    if hasattr(s,'humans'):
        from inhabitants_art import sprite,pixels
        from inhabitants import relative
        left=(s.bgl-(0x8000-150*32))&65535
        for a in s.humans+s.enemies:
            if a.state=='dead':continue
            xx=96+2*(((a.x-left)&65535)>>10);yy=7+(a.py>>3)
            if a.kind in ('bomber','pod','swarmer'):
                blip={'bomber':0x8888,'pod':0xcccc,'swarmer':0x2424}[a.kind]
                f.pair(xx,yy,blip>>8);f.pair(xx,yy+1,blip&255)
            else:
                f.pair(xx,yy,0x66 if a.kind=='human' else 0x44 if a.kind=='lander' else 0x33 if a.kind=='baiter' else 0xcc)
                f.pair(xx,yy+1,0x66 if a.kind=='human' else 0x33)
            x=int(relative(a.x,s.bgl));y=a.py
            if not 0<=x<302:continue
            w,h,data=sprite(a,x&1)
            if a.appear:
                # SAMEXAP7 EWRITE: spread intact packed 2x2 blocks, fixed colours.
                w,h,even=sprite(a,0)
                for xx,yy,b0,b1 in blocks(x//2,y,w,h,even,a.appear):
                    f.pair(xx,yy,b0);f.pair(xx,yy+1,b1)
            else:f.packed(x&~1,y,w,h,data)
        from inhabitants_art import MINE
        if getattr(s,'mines',[]):
            # DEFB6 CBOMB: PCRAM+$A=white / +$C=black for three ticks;
            # both select COLTAB[SEED & $1f] for the next six ticks.
            phase = s.tick % 9
            colour = getattr(s, 'mine_cycle_colour', LASER_COLORS[0])
            p[10] = 0xff if phase < 3 else colour
            p[12] = 0 if phase < 3 else colour
            for m in s.mines:
                xx=int(relative(m.x,s.bgl));f.packed(xx&~1,m.y>>8,2,3,MINE[(s.tick//9)%2][xx&1])
        for a in s.shots:
            xx=int(relative(a.x,s.bgl));yy=a.y>>8
            f.pixel(xx,yy,9);f.pixel(xx+1,yy,10);f.pixel(xx,yy+1,12)
        for e in s.enemy_explosions:
            for xx,yy,b0,b1 in e.blocks(s.bgl):
                f.pair(xx,yy,b0);f.pair(xx,yy+1,b1)
            xx,yy=e.center(s.bgl)
            if 0<=xx<=304 and 42<=yy<=255:
                f.pair(xx,yy,0);f.pair(xx,yy+1,0)
        for x,y,n,t in s.popups:
            score(f,int(relative(x,s.bgl)),max(43,y-14),str(n),s.tick)
    # Original LASR/LASL packed-byte beam, including persistent fizzle holes.
    for l in s.lasers:
        for x,byte in l.cells.items():f.pair(x,l.y,byte)
    # source odd/even nibble flavours; do not flip an arbitrary modern sprite.
    x=(s.plax16>>8)*2;y=s.screen_y;odd=bool(s.plax16&0x80)
    data=(SHIP_RIGHT_ODD if odd else SHIP_RIGHT) if s.direction>0 else (SHIP_LEFT_ODD if odd else SHIP_LEFT)
    # THOUT/THOUT1: five packed idle bytes, additional seven during thrust.
    # Exact placement, deterministic colour data (original RNG boot sequence pending).
    if hyper>=16:
        even=SHIP_RIGHT if s.direction>0 else SHIP_LEFT
        for xx,yy,b0,b1 in blocks(x//2,y,8,6,even,max(1,47-(hyper-16))):
            f.pair(xx,yy,b0);f.pair(xx,yy+1,b1)
    elif not hyper and not death and not getattr(s,'done',False):
        col=x-2 if s.direction>0 else x+16
        for j in range(5):
            a=(s.tick//4*17+j*29+0x76)&255;f.pair(col,y+1+j,a)
        if thrust:
            for offset,ys in ((1,(2,3,4)),(2,(2,3,4)),(3,(3,))):
                for j in ys:f.pair(col-2*offset*s.direction,y+j,(s.tick//4*31+j*19+offset*37)&255)
        f.packed(x,y,8,6,data)
    elif death:
        if age<32 and age%4>=2:
            # PDEATH: MONO translates all nonzero nibbles to palette index B.
            p[11]=GLOW[age//4]
            mono=bytes((0xb0 if b&0xf0 else 0)|(0x0b if b&15 else 0) for b in data)
            f.packed(x,y,8,6,mono)
        elif age>=GLOW_TICKS+FLASH_TICKS and s.player_explosion:
            p[11]=s.player_explosion.color
            player_explosion_framebuffer(f,s.player_explosion)
    if 0<hyper<=15:f.clear_rect(0,42,BW,BH-42)
    return f.rgb(p)
