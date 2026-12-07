"""Native stage-one world: DEFA7 ASTST/PLRES/GEXEC and DEFB6 ASTRO,
LANDST/LANDS/LANDG/LANDF, AFALL/AFALL2, SCZ0. No CPU emulation.
Timing uses logical ticks; scheduler/raster ordering and effects are provisional.
"""
from dataclasses import dataclass
from flight import Flight, signed, ALTITUDE
from effects import EnemyExplosion, PlayerExplosion, DEATH_TICKS, GLOW_TICKS, FLASH_TICKS
from assets import LASER_COLORS

MASK=65535

def altitude(x):return ALTITUDE[(x&MASK)>>6]
def relative(x,bgl):return signed(x-bgl)/32
def visible(x,bgl):return 0<=((x-bgl)&MASK)<9600
def in_active(x,bgl):return ((x-bgl+3200)&MASK)<16000

from rng import RandomSource

@dataclass(eq=False)
class Actor:
    kind:str
    x:int
    y:int
    vx:int=0
    vy:int=0
    state:str='walk'
    frame:int=0
    direction:int=-1
    target:object=None
    wake:int=0
    shot:int=1
    appear:int=0
    active:bool=True
    @property
    def py(self):return self.y>>8

@dataclass
class Shot:
    x:int;y:int;vx:int;vy:int;life:int=130

from waves import WaveLogic
from difficulty import apply_intra
from restoration import WorldSave

class World(Flight,WaveLogic):
    def __init__(self,invincible=False,progression=False):
        super().__init__();self.invincible=invincible;self.score=0;self.lives=3;self.bombs=3;self.next_bonus=10000;self.bonus_interval=10000
        self.init_wave_logic(progression);self.rng=RandomSource();self.humans=[];self.enemies=[];self.shots=[];self.enemy_explosions=[];self.popups=[];self.events=[]
        self.mutant_xv=0x0c;self.mutant_yv=0x0062;self.mutant_ry=1;self.mutant_shot=0x2a;self.delta_counter=40;self.exec_phase=1
        self.planet=True;self.terrain_burst=0;self.terrain_phase='idle';self.terrain_wake=0;self.terrain_flash=0
        self.baiter_interval=0xd4;self.baiter_timer=0xd4;self.baiter_shot=15;self.baiter_seek=240;self.baiters_enabled=True
        self.bomb_lock=0;self.bomb_flash_ticks=0;self.bomb_held=False;self.hyper_age=0;self.hyper_held=False
        self.reserve=15;self.spawn_timer=1;self.target_cursor=0;self.walk_cursor=0;self.done=False;self.death=0;self.death_age=0;self.player_explosion=None;self.old_actor_rects=[];self.saved_world=None;self.respawn_wait=0;self.bonus_after_death=False
        # PLRES: two in each quadrant, two random leftovers. Initial Y=$E0.
        for q in range(4):
            for _ in range(2):self.add_human(q*0x4000)
        for _ in range(2):self.add_human(None)
    def rescue_test(self):
        """Place an abducting Lander near the ship for testing, not original wave startup."""
        self.baiters_enabled=False
        self.reserve=0;self.enemies.clear();self.shots.clear()
        h=self.humans[0];h.x=(self.bgl+180*32)&MASK;h.y=150<<8;h.vy=~0x70;h.state='abducted';h.active=True
        e=Actor('lander',h.x,138<<8,vy=~0x70,state='lift',target=h,wake=self.tick+4,shot=74)
        self.enemies.append(e)
    def mutant_test(self):
        """Artificial late-wave test; equivalent to six original WDELT updates."""
        self.baiters_enabled=False
        self.reserve=0;self.enemies.clear();self.shots.clear()
        for _ in range(6):self.advance_mutant_difficulty()
        for dx,y in ((155,102),(-48,150)):
            e=Actor('mutant',(self.plabx+dx*32)&MASK,y<<8,state='seek')
            self.enemies.append(e);self.mutate(e)
    def explosion_test(self):
        """Place stationary examples in the flight path for effect inspection."""
        self.baiters_enabled=False
        self.reserve=0;self.enemies.clear();self.shots.clear()
        for kind,x in (('lander',150),('mutant',232)):
            self.enemies.append(Actor(kind,(self.bgl+x*32)&MASK,(self.screen_y-1)<<8,state='seek',wake=self.tick+100000,shot=100000))
    def human_test(self):
        """Isolated laser test; artificial stationary target arrangement."""
        self.baiters_enabled=False
        self.reserve=0;self.enemies.clear();self.shots.clear()
        self.humans=[Actor('human',(self.bgl+x*32)&MASK,(self.screen_y-1)<<8,state='walk') for x in (150,232)]
        # Keep the test running until both targets can be inspected.
        self.enemies.append(Actor('lander',0x8000,80<<8,state='seek',wake=self.tick+100000,shot=100000))
    def planet_test(self):
        """Artificial last-human test; press fire or wait for the first death."""
        self.baiters_enabled=False;self.reserve=0;self.enemies.clear();self.shots.clear()
        self.humans=[Actor('human',(self.bgl+150*32)&MASK,(self.screen_y-3)<<8,state='walk')]
        self.enemies.append(Actor('lander',0x8000,80<<8,state='seek',wake=self.tick+100000,shot=100000))
    def baiter_test(self):
        """Keep a distant Lander and start the original Baiter timer close to expiry."""
        self.reserve=0;self.enemies.clear();self.shots.clear()
        self.enemies.append(Actor('lander',0x8000,80<<8,state='seek',wake=self.tick+100000,shot=100000))
        self.baiter_timer=1
    def start_terrain_destruction(self):
        # TERBLO immediately erases terrain and mini-terrain, then starts TBLP0.
        self.planet=False;self.terrain_burst=0;self.terrain_phase='burst';self.terrain_wake=self.tick
    def terrain_destruction(self):
        # TBLP0/TBL3/TBL4: 16 pairs, 2 ticks flash, RMAX((iteration>>3)+1) black ticks.
        from inhabitants_art import TERRAIN_EXPLOSION
        if self.terrain_phase=='idle' or self.tick<self.terrain_wake:return
        if self.terrain_phase=='burst':
            for _ in range(2):
                a=self.rng.rand();x=(self.bgl+((a&0x3f)<<8)+self.rng.hi)&MASK
                e=EnemyExplosion.start(x,altitude(x),8,6,TERRAIN_EXPLOSION,self.bgl)
                if e is not None:
                    # $9C00-$9FFF contains sixteen $40-byte expansion slots.
                    # Approximate the circular overwrite policy with FIFO for terrain bursts.
                    if len(self.enemy_explosions)>=16:self.enemy_explosions.pop(0)
                    self.enemy_explosions.append(e)
            self.terrain_flash=LASER_COLORS[self.rng.seed&31]
            self.events.append('terrain_flash');self.terrain_phase='gap';self.terrain_wake=self.tick+2
        elif self.terrain_phase=='gap':
            self.terrain_flash=0;self.terrain_phase='next';self.terrain_wake=self.tick+self.rng.rmax((self.terrain_burst>>3)+1)
        else:
            self.terrain_burst+=1
            if self.terrain_burst==16:
                self.terrain_phase='idle';self.events.append('terrain_end')
            else:
                self.terrain_phase='burst';self.terrain_destruction()
    def baiter_clock(self):
        # DEFA7 GEX00-GEX11: Baiters do NOT count toward wave completion.
        remaining=self.reserve+sum(e.kind!='baiter' for e in self.enemies)
        if not remaining or not self.baiters_enabled:return
        if remaining<=8:
            limit=(self.baiter_interval>>(2 if remaining<=3 else 1))+1
            self.baiter_timer=min(self.baiter_timer,limit)
        self.baiter_timer-=1
        if self.baiter_timer<=0:
            self.baiter_timer=self.baiter_interval if remaining>=4 else self.rng.rmax(self.baiter_interval>>2)
            if sum(e.kind=='baiter' for e in self.enemies)<12:self.spawn_baiter()
    def spawn_baiter(self):
        # UFOST: LDD SEED uses SEED and HSEED; masked relative X; Y from low byte of sum.
        x=(self.bgl+((self.rng.seed&31)<<8)+self.rng.hi)&MASK
        e=Actor('baiter',x,(42+((x&255)>>1))<<8,state='seek',wake=self.tick+6,shot=8,appear=47 if visible(x,self.bgl) else 0,active=True)
        self.enemies.append(e);self.baiter_velocity(e,True)
        if e.appear:self.events.append('appear')
        self.events.append('baiter_spawn');return e
    def baiter_velocity(self,e,force=False):
        # UFONV: only recalculate when random > UFOSK; preserve velocity in dead zones.
        if not force and self.rng.seed<=self.baiter_seek:return
        dx=signed(e.x-self.plabx);dy=signed(e.py-self.screen_y,8)
        if ((dx+640)&MASK)>1280:e.vx=signed((64 if dx<0 else -64)+signed(self.plaxv>>8))
        if ((dy+10)&255)>20:e.vy=signed((256 if dy<0 else -256)+self.playv)>>1
    def baiter(self,e):
        # UFOLP: every six ticks, animation cycles three pictures. Seek check on wrap.
        if not e.appear:
            self.fire_enemy(e);e.frame=(e.frame+1)%3
            if e.frame==0:self.baiter_velocity(e)
        e.wake=self.tick+6
    def advance_mutant_difficulty(self):
        # BLK71 WVTAB, DEFA7 WDELT: reject increments outside byte bounds.
        # Wave-one SZYV high byte has delta $08 but max $01, so stays zero.
        if self.mutant_xv+8<=0x60:self.mutant_xv+=8
        low=self.mutant_yv&255
        if low+8<=0xff:self.mutant_yv=(self.mutant_yv&0xff00)|(low+8)
        if self.mutant_shot-2>=8:self.mutant_shot-=2
        # WVTAB intra-wave deltas: UFO interval -12, firing -1, seek threshold -12.
        if self.baiter_interval-12>=0x18:self.baiter_interval-=12
        if self.baiter_shot-1>=3:self.baiter_shot-=1
        if self.baiter_seek-12>=40:self.baiter_seek-=12
    def add_human(self,quadrant):
        self.rng.rand();w=self.rng.word();x=w if quadrant is None else quadrant+(w&0x1fff)
        h=Actor('human',x,0xe000,direction=1 if w&1 else -1);h.active=in_active(x,self.bgl);self.humans.append(h);return h
    def points(self,n,x=None,y=None):
        # SCORE keeps four packed BCD bytes, but RCHK compares only low six digits.
        # Replay threshold is three BCD bytes; addition has no carry beyond them.
        self.score=(self.score+n)%100_000_000
        if self.score%1_000_000>=self.next_bonus:
            self.next_bonus=(self.next_bonus+self.bonus_interval)%1_000_000
            # PLAS counts spare ships during play; native lives includes current ship.
            self.lives=(self.lives%256)+1;self.bombs=(self.bombs+1)&255
            self.events.append('extra_life')
        if x is not None:self.popups.append((x,y,n,50))
    def target(self):
        for _ in range(len(self.humans)):
            self.target_cursor=(self.target_cursor+1)%len(self.humans)
            h=self.humans[self.target_cursor]
            if h.state!='dead':return h
        return None
    def spawn(self):
        self.rng.rand();x=self.rng.word();v=self.rng.rmax(self.lander_xmax);v=~v if v&1 else v
        e=Actor('lander',x,44<<8,vx=v,vy=self.lander_yv,state='seek',target=self.target(),wake=self.tick+6,shot=self.rng.rmax(self.lander_shot),appear=47 if visible(x,self.bgl) else 0,active=True)
        self.enemies.append(e)
        if e.appear:self.events.append('appear')
        if not e.target:self.mutate(e)
        return e
    def mutate(self,e):
        e.kind='mutant';e.state='seek';e.target=None;e.appear=0;e.shot=self.mutant_shot
        # SCZ00 falls straight through to SCZ0, not a three-tick idle.
        self.mutant(e)
    def kill_human(self,h,hit=None):
        if h.state=='dead':return
        # ASTK1 replaces the human picture with ASXP1 and shifts world X
        # left by $40 (two pixels) before calling XSVCT.
        from inhabitants_art import HUMAN_EXPLOSION
        effect=EnemyExplosion.start((h.x-0x40)&MASK,h.py,4,8,HUMAN_EXPLOSION,self.bgl,hit)
        if effect is not None:self.enemy_explosions.append(effect)
        # DEFB6 ASTKIL/ASTK1 calls AHSND ($11) on humanoid destruction.
        # human_lost tracks the casualty; human_hit triggers the existing
        # E0-priority native sound sequence. This must also run for a laser hit.
        h.state='dead';self.events.append('human_lost');self.events.append('human_hit')
        if self.planet and not any(h.state!='dead' for h in self.humans):self.start_terrain_destruction()
    def kill_enemy(self,e,hit=None):
        if e not in self.enemies:return
        if e.state in ('lift','absorb') and e.target and e.target.state=='abducted':
            h=e.target;h.state='fall';h.vx=h.vy=0;h.wake=self.tick;self.events.append('fall')
        # EXST uses the currently displayed sprite's even flavour, saved at death.
        from inhabitants_art import sprite
        w,h,data=sprite(e,0)
        ex,ey=e.x,e.py
        if e.kind=='swarmer':
            from inhabitants_art import SWARM_EXPLOSION
            w,h,data=4,8,SWARM_EXPLOSION;ex=(ex-0x40)&MASK;ey-=2
        effect=EnemyExplosion.start(ex,ey,w,h,data,self.bgl,hit)
        if effect is not None:self.enemy_explosions.append(effect)
        self.enemies.remove(e);self.points({'baiter':200,'bomber':250,'pod':1000}.get(e.kind,150));self.events.append('enemy_hit');self.events.append('enemy_hit:'+e.kind)
        if e.kind=='pod':self.release_swarmers(e)
    def catch(self,h):
        if h.state!='fall':return
        h.state='carry';h.vx=h.vy=0;self.points(500,h.x,h.py);self.events.append('catch')
    def land(self,h,n):
        h.state='walk';h.vx=h.vy=0;self.points(n,h.x,h.py);self.events.append('rescue')
    def human_walk(self):
        # ASTRO rotates through sixteen target entries, one every two ticks.
        if self.tick%2:return
        self.walk_cursor=(self.walk_cursor+1)%16
        if self.walk_cursor>=len(self.humans):return
        h=self.humans[self.walk_cursor]
        if h.state!='walk' or not visible(h.x,self.bgl):return
        if self.rng.seed<=8:h.direction=-h.direction
        else:
            target=min(232,altitude(h.x)+(4 if h.direction<0 else 15))
            h.y+=((target>h.py)-(target<h.py))*256
            h.frame^=1
        h.x=(h.x+32*h.direction)&MASK
    def fire_enemy(self,e):
        e.shot-=1
        if e.shot>0:return
        e.shot=self.rng.rmax(self.lander_shot if e.kind=='lander' else self.baiter_shot if e.kind=='baiter' else self.mutant_shot)
        if not visible(e.x,self.bgl) or len(self.shots)+len(self.mines)>=20 or e.appear:return
        # SHOOT: packed screen-coordinate signed 8-bit difference, x4; optional player velocity.
        # Shell X is in packed-screen Q8.8; convert to world Q11.5 (divide by four).
        dx=signed((signed(self.plabx-e.x)>>6)+((self.rng.seed&31)-16),8)
        if self.rng.seed>120:dx+=signed(self.plaxv>>8)
        dy=signed(self.screen_y-e.py+((self.rng.lo&31)-16),8)*4
        self.shots.append(Shot(e.x,e.y,dx,dy));self.events.append('enemy_fire');self.events.append('enemy_fire:'+e.kind)
    def lander(self,e):
        h=e.target
        if e.state in ('seek','grab'):
            if h is None or h.state!='walk':
                e.target=self.target();h=e.target;e.state='seek'
                if h is None:self.mutate(e);return
                # DEFB6 LANDS0 -> LNDSAA -> GTARG -> LANDSA:
                # A carried/abducted humanoid remains in the TLIST but cannot
                # be kidnapped.  Crucially, LANDS0 does NOT stop processing:
                # it continues its six-tick cruise/animation and LSHOT even
                # when every remaining humanoid is unavailable for pickup.
            if h.state=='walk' and e.state=='seek' and (e.x>>8)&0xfc==(h.x>>8)&0xfc:
                e.state='grab';e.vx=e.vy=0;e.frame=0
            if e.state=='seek':
                gap=altitude(e.x)-50-e.py
                e.vy=self.lander_yv if gap>0 else (~self.lander_yv if gap<-20 else 0)
                if not e.appear:self.fire_enemy(e);e.frame=(e.frame+1)%3
                e.wake=self.tick+6;return
            # LANDG: direct pixel adjustments independent of velocity integrator.
            ex=e.x&0xffe0;hx=h.x&0xffe0
            if ex!=hx:e.x=(e.x+(32 if signed(ex)<signed(hx) else -32))&MASK
            goal=h.py-12
            if goal!=e.py:e.y+=self.lander_yv if goal>e.py else ~self.lander_yv
            elif ((e.x+0x40-h.x)&MASK)<=0x80:
                e.state='lift';e.vy=~self.lander_yv;h.state='abducted';h.vy=e.vy;self.events.append('abduct');e.wake=self.tick+4;return
            self.fire_enemy(e);e.wake=self.tick+1;return
        # LANDF never checks the target slot during ascent. Even if the
        # astronaut is shot, the Lander flies to YMIN+8 before LNDFXA
        # notices the empty target slot and returns it to the reserve.
        if e.state=='lift':
            if e.py>50:
                self.fire_enemy(e);e.wake=self.tick+4;return
            e.state='absorb'
            # LANDFX: LSKSND starts as the Lander begins absorbing a humanoid.
            self.events.append('absorb')
        if e.state=='absorb':
            if h is None or h.state=='dead':
                self.enemies.remove(e);self.reserve+=1;return
            e.vy=h.vy=0
            if h.py>e.py:
                h.y-=256;e.wake=self.tick+1
                # LNDFXA: direct SNDOUT $12 each pull step, *not* a
                # one-time sound on completion of the mutation.
                self.events.append('absorb_pulse')
            else:
                self.kill_human(h,((int(relative(h.x,self.bgl))&~1)+2,h.py))
                self.mutate(e);self.events.append('mutation')
    def mutant(self,e):
        # DEFB6 SCZ0: signed CMPY/BGE; not a shortest-path wrap calculation.
        e.vx=self.mutant_xv if signed(self.plabx)>=signed(e.x) else -self.mutant_xv
        close=((self.plabx-e.x+380)&MASK)<=0x700
        dy=self.screen_y-e.py
        v=self.mutant_yv
        if close:
            e.vy=v if dy>=0 else ~v  # SCZ6/7: seek player height
        elif dy>0:
            e.vy=~v if dy<=8 else 0  # SCZ2/3: avoid same firing line
        else:
            e.vy=v if signed(dy,8)>-8 else 0
        # SCZ5 falls through to SCZ10 even OFF screen. SCZ7 checks OBJX
        # only in the close branch. OBJX approximated by native visibility.
        if not close or visible(e.x,self.bgl):
            hop=self.mutant_ry if self.rng.seed&128 else -self.mutant_ry
            y=(e.py+hop)&255
            if y<42:y=240
            e.y=(y<<8)|(e.y&255)
            self.fire_enemy(e)
        e.wake=self.tick+3
    def integrate(self):
        # SCPROC: ISCAN every eight ticks, OSCAN two ticks later.
        # Two ASLB/ROLA pairs multiply inactive velocity by FOUR, not eight.
        for a in self.humans+self.enemies:
            if a.state=='dead':continue
            n=1 if a.active else (4 if self.tick%8==0 else 0)
            a.x=(a.x+n*a.vx)&MASK;a.y+=n*a.vy
            if a.kind!='human':
                if a.py<42:a.y=(240<<8)|(a.y&255)
                elif a.py>240:a.y=(42<<8)|(a.y&255)
            if self.tick%8==0 and not a.active and in_active(a.x,self.bgl):a.active=True
            if self.tick%8==2 and a.active and not in_active(a.x,self.bgl):a.active=False
    def fall_logic(self):
        for h in self.humans:
            if h.state=='fall' and self.tick>=h.wake:
                if h.vy+8<0x300:h.vy+=8
                if h.py>=altitude(h.x):
                    if h.vy<=0xe0:self.land(h,250)
                    else:self.kill_human(h,((int(relative(h.x,self.bgl))&~1)+2,h.py+7))
                h.wake=self.tick+4
            if h.state=='carry':
                h.x=(self.plabx+128)&MASK;h.y=(self.screen_y+10)<<8
                if h.py>altitude(h.x):self.land(h,500)
    def hit_test(self):
        from inhabitants_art import pixels
        # Source lasers are screen-space; test visible nonzero pixels in the actual sprite.
        for a in list(self.enemies)+self.humans:
            if a.state in ('dead','carry') or a.appear:continue
            x=relative(a.x,self.bgl);y=a.py
            if x<-16 or x>=312:continue
            pix=pixels(a,int(x)&1);sx=int(x)//2*2
            for l in self.lasers[:]:
                hit=next(((sx+px,y+py) for px,py in pix if y+py==l.y and l.cells.get((sx+px)&~1,0)&(0xf0 if (sx+px)%2==0 else 15)),None)
                if hit is None:continue
                self.lasers.remove(l)
                if a.kind=='human':self.kill_human(a,hit)
                else:self.kill_enemy(a,hit)
                break
        # COLCHK/COLIDE (DEFA7): object collision vector executes BEFORE PLEND.
        # Compare the original packed nibble sprites, not their bounding boxes.
        # This also avoids the false-positive contact deaths in v05.
        for h in self.humans:
            if not self.hyper_age and h.state=='fall' and abs(relative(h.x,self.plabx))<14 and abs(h.py-self.screen_y)<9:self.catch(h)
        if self.invincible or self.death or self.done or self.hyper_age:return

        from assets import SHIP_LEFT, SHIP_LEFT_ODD, SHIP_RIGHT, SHIP_RIGHT_ODD
        from inhabitants_art import MINE
        ship_x=(self.plax16>>8)*2
        ship_y=self.screen_y
        odd=bool(self.plax16&0x80)
        ship=(SHIP_RIGHT_ODD if odd else SHIP_RIGHT) if self.direction>0 else (SHIP_LEFT_ODD if odd else SHIP_LEFT)
        # Packed column-major display, 8 columns of two pixels, six rows.
        opaque={(ship_x+2*col+nibble,ship_y+row)
                for col in range(8) for row in range(6) for nibble in (0,1)
                if ship[col*6+row] & (0xf0 if nibble==0 else 0x0f)}

        # COLCHK checks the object list before the shell list. A collision
        # calls the touched object's own kill handler (and awards its points),
        # then saves the reduced world population and kills the player.
        for a in tuple(self.enemies):
            if a.appear or not a.active:continue
            x=int(relative(a.x,self.bgl));y=a.py
            if x<=ship_x-16 or x>=ship_x+16 or y<=ship_y-8 or y>=ship_y+6:continue
            sx=x&~1
            hit=next(((sx+px,y+py) for px,py in pixels(a,x&1)
                      if (sx+px,y+py) in opaque),None)
            if hit is not None:
                self.kill_enemy(a,hit)   # [OCVECT,X] -- includes Pod->Swarmer etc.
                self.lose_life(preserve_collision_explosion=True)  # PLEND/PLSAV after kill; keep EXST alive
                return

        # GETSHL/BKIL: hostile shells hit the ship, disappear, and award 25.
        # Their explosion is erased when the player-death screen begins.
        for shell in tuple(self.shots):
            x=int(relative(shell.x,self.bgl));y=shell.y>>8
            if {(x,y),(x+1,y),(x,y+1)} & opaque:
                self.shots.remove(shell)
                self.points(25)
                self.events.append('projectile_hit')
                self.lose_life()
                return
        # Bomber mines use the same shell collision handler as other shots.
        for mine in tuple(self.mines):
            x=int(relative(mine.x,self.bgl));y=mine.y>>8
            picture=MINE[(self.tick//9)%2][x&1]
            sx=x&~1
            if any((sx+2*col+nibble,y+row) in opaque
                   for col in range(2) for row in range(3) for nibble in (0,1)
                   if picture[col*3+row] & (0xf0 if nibble==0 else 0x0f)):
                self.mines.remove(mine)
                self.points(25)
                self.events.append('projectile_hit')
                self.lose_life()
                return
    def smart_bomb(self):
        """SBOMB: kill displayed, unprotected enemies via their kill vectors."""
        if self.bomb_lock or not self.bombs or self.death or self.hyper_age:return False
        self.bombs-=1;self.bomb_lock=28;self.bomb_flash_ticks=8
        self.events.append('smart_bomb')
        from inhabitants_art import sprite
        # Original DEFA7 SBMB00 restarts at OPTR after EACH kill vector.
        # A Pod's kill vector creates Swarmers at the head of that list;
        # they must also be processed by this very same bomb, rather than
        # escaping because of a one-time Python list snapshot.
        while True:
            target=None
            for e in self.enemies:
                x=int(relative(e.x,self.bgl));w,h,_=sprite(e,x&1)
                # OBJX nonzero and OTYP < 2; appearance sprites are protected.
                if e.active and not e.appear and 0<=x<300 and 42<=e.py<=240 and (x&~1)+2*w<=312:
                    target=e
                    break
            if target is None:break
            self.kill_enemy(target)
        return True
    def begin_hyper(self):
        """HYPER: clear the active raster, wait 15 ticks, then choose destination."""
        self.hyper_age=1;self.lasers.clear();self.old_actor_rects=[];self.old_ship_rect=None
        self.events.append('hyper_start')
    def hyper_destination(self):
        # LDD SEED is the seed and adjacent HSEED byte, NOT HSEED/LSEED.
        self.shots.clear();self.mines.clear();self.bgl=(self.rng.seed<<8)|self.rng.hi
        self.direction=1 if self.rng.hi&1 else -1
        self.plax16=0x2000 if self.direction>0 else 0x7000
        self.play16=(42+(self.rng.hi>>1))<<8
        self.plaxv=self.playv=self.bgdelt=0
        self.plabx=(self.bgl+((self.plax16>>2)&0xffe0))&MASK
        self.terrain.advance(self.bgl);self.star_output=None;self.star_erase=None
        self.old_actor_rects=[];self.old_ship_rect=None
        self.enemy_explosions.clear();self.events.append('appear')
    def power_test(self):
        """Artificial targets: two visible, one distant, and one protected appearance."""
        self.explosion_test();self.reserve=0
        self.enemies.append(Actor('lander',0x8000,80<<8,state='seek',wake=100000,shot=100000,active=False))
        self.enemies.append(Actor('lander',250*32,80<<8,state='seek',wake=100000,shot=100000,appear=47))
    def respawn_test(self):
        """Artificial later-wave death with casualties and a mixed population."""
        self.start_wave(3)
        self.humans[0].state='dead';self.humans[1].state='carry'
        self.humans[2].state='abducted';self.humans[3].state='fall'
        self.reserve=7
        self.enemies.extend([Actor('lander',6000,100<<8,state='lift',target=self.humans[2]),
                             Actor('mutant',9000,90<<8,state='seek'),
                             Actor('baiter',12000,100<<8,state='seek')])
        pod=next(e for e in self.enemies if e.kind=='pod')
        self.enemies.remove(pod);self.spawn_swarmers(pod,5)
        for _ in range(3):apply_intra(self)
        self.lose_life()
    def lose_life(self, preserve_collision_explosion=False):
        if self.death or self.respawn_wait or self.done:return
        # PLEND calls PLSAV before PDEATH, while all population counters are valid.
        self.saved_world=WorldSave.capture(self)
        self.hyper_age=0;self.bomb_flash_ticks=0;self.bomb_lock=0;self.old_actor_rects=[];self.old_ship_rect=None;self.lives-=1;self.death=DEATH_TICKS;self.death_age=0;self.player_explosion=PlayerExplosion((self.plax16>>8)+4,self.screen_y+3);self.shots.clear();self.mines.clear();self.lasers.clear()
        # General deaths retain the established screen-clear behaviour. When
        # ship contact killed an enemy, keep EXST/EXPU running through PDEATH.
        if not preserve_collision_explosion:self.enemy_explosions.clear()
        self.terrain_phase='idle';self.terrain_flash=0;self.events.append('death')
    def prepare_respawn(self):
        # PLSTR0: reset presentation and live process/object lists, not score or saved parameters.
        self.enemies.clear();self.humans.clear();self.shots.clear();self.mines.clear();self.lasers.clear();self.enemy_explosions.clear();self.bomber_groups.clear();self.popups.clear()
        self.plax16=0x2000;self.play16=0x8000;self.plaxv=self.playv=0;self.direction=1;self.bgl=0;self.plabx=0x800;self.bgdelt=0;self.reverse_lock=0;self.last_fire=False;self.terrain.advance(0);self.old_actor_rects=[];self.old_ship_rect=None
        from flight import Fizzle
        self.fizzle=Fizzle();Flight.__post_init__(self)
        self.target_cursor=self.walk_cursor=0;self.terrain_phase='idle';self.terrain_burst=self.terrain_flash=0;self.hyper_age=self.bomb_flash_ticks=self.bomb_lock=0
        self.player_explosion=None;self.death_age=0
        self.planet=bool(self.saved_world.humans)
    def finish_respawn(self):
        if self.saved_world is not None:
            self.saved_world.restore(self);self.saved_world=None
    def finish_death(self):
        # PLE01: award the completed-wave bonus even if the last ship died.
        if self.progression and self.saved_world.remaining==0:
            self.bonus_after_death=True;self.saved_world=None;self.begin_bonus();return
        if self.lives<=0:
            self.done=True;return
        self.prepare_respawn()
        if self.progression:self.respawn_wait=96  # PLS01 NAP $60 before PLRES.
        else:self.finish_respawn()  # isolated effect tests omit the inter-ship wait.
    def step(self,**controls):
        self.events=[]
        if getattr(self,'_test_collision_pending',False):
            self._test_collision_pending=False
            self.hit_test()   # isolated visual test; keep collision/death events for audio
            return
        bomb=controls.pop('smart_bomb',False);hyper=controls.pop('hyperspace',False)
        new_hyper=hyper and not self.hyper_held;self.hyper_held=hyper
        new_bomb=bomb and not self.bomb_held;self.bomb_held=bomb
        if self.done:return
        if self.bonus_age:self.bonus_step();return
        if self.respawn_wait:
            self.tick+=1;self.respawn_wait-=1
            if not self.respawn_wait:self.finish_respawn()
            return
        if self.bomb_flash_ticks:self.bomb_flash_ticks-=1
        if self.bomb_lock:
            # SBX10 polls held switch after flash + ten ticks; then ten quiet ticks.
            if self.bomb_lock!=10 or not bomb:self.bomb_lock-=1
        if self.death:
            self.death-=1;self.death_age+=1;self.tick+=1
            # On ship/enemy contact, COLIDE already started EXST. The normal
            # enemy sprite is gone, but its expanding pieces must keep ticking
            # while PDEATH animates the player, even though gameplay is frozen.
            if self.enemy_explosions:
                self.enemy_explosions=[e for e in self.enemy_explosions if e.step()]
            if self.death_age>=GLOW_TICKS+FLASH_TICKS and self.death:
                self.player_explosion.step()
            if not self.death:self.finish_death()
            return
        if new_hyper and not self.hyper_age:
            self.begin_hyper();self.tick+=1;self.rng.rand();return
        if self.hyper_age:
            self.hyper_age+=1
            if self.hyper_age<=15:
                self.tick+=1;self.rng.rand();return
            if self.hyper_age==16:self.hyper_destination()
            elif self.hyper_age>=56:
                self.hyper_age=0
                # HYP2: LSEED > 192 means death, even if no enemy was hit.
                if self.rng.lo>192 and not self.invincible:self.lose_life();return
                self.events.append('hyper_end')
        elif new_bomb and not self.bomb_lock:self.smart_bomb()
        # OPROC erases the old screen-address rectangle, not its world
        # position remapped against the new camera. Capture before scrolling.
        from inhabitants_art import sprite
        self.old_actor_rects=[]
        for a in self.humans+self.enemies:
            if a.state=='dead' or a.appear or not a.active:continue
            x=int(relative(a.x,self.bgl));y=a.py
            if 0<=x<300 and 42<=y<=240:
                w,h,_=sprite(a,x&1)
                if (x&~1)+2*w<=312:self.old_actor_rects.append((x&~1,y,2*w,h))
        if self.hyper_age:
            self.old_ship_rect=None;self.tick+=1;self.update_stars(self.bgl)
        else:super().step(**controls)
        self.rng.rand()
        if self.tick%15==self.exec_phase:
            # GEXEC/GEX5: decrement the 40-wake counter every 15 ticks.
            self.delta_counter-=1
            if self.delta_counter==0:
                apply_intra(self);self.delta_counter=40
            self.baiter_clock()
            self.spawn_timer-=1
            landers=sum(e.kind=='lander' for e in self.enemies)
            if self.spawn_timer<=0 or not landers:
                self.spawn_timer=self.wave_time
                if self.reserve and landers<8:
                    for _ in range(min(self.wave_size,self.reserve)):
                        self.spawn();self.reserve-=1
        self.integrate();self.human_walk()
        for e in self.enemies[:]:
            if e.appear:
                e.appear-=1
                if (((e.x-self.bgl)>>8)+12)&0xc0:e.appear=0
            if self.tick>=e.wake:
                if e.kind=='lander':self.lander(e)
                elif e.kind=='baiter':self.baiter(e)
                elif e.kind=='mutant':self.mutant(e)
                elif e.kind=='swarmer':self.swarmer(e)
        if self.wave>=2:self.bomber_step();self.mine_step()
        if self.death:return  # do not mutate the saved population after a mine collision
        self.fall_logic()
        for s in self.shots:s.x=(s.x+s.vx)&MASK;s.y+=s.vy;s.life-=1
        self.shots=[s for s in self.shots if s.life>0 and 42<=s.y>>8<=240 and -16<=relative(s.x,self.bgl)<320]
        self.enemy_explosions=[e for e in self.enemy_explosions if e.step()]
        self.hit_test()
        if self.death:return
        self.terrain_destruction()
        self.popups=[(x,y,n,t-1) for x,y,n,t in self.popups if t>1]
        # DEFA7 GEXEC/WVCHK tests only the counted enemy populations
        # (Lander reserve, Landers, Bombers, Pods, Swarmers, Mutants,
        # reserve Mutants). Explosion animation, falling humans, and
        # terrain presentation do not gate normal gameplay wave completion.
        # Preserve the isolated non-progression effect tests until the effects
        # finish, so their visual diagnostics can still run to completion.
        if (not self.reserve and not any(e.kind!='baiter' for e in self.enemies)
                and not self.death and not self.hyper_age
                and (self.progression or (not self.enemy_explosions and self.terrain_phase=='idle'
                    and not any(h.state in ('fall','carry') for h in self.humans)))):
            self.enemies.clear()
            if self.progression:self.begin_bonus()
            else:self.done=True
