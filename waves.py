"""Wave 2 native logic: BLK71 WVTAB, DEFB6 PRBST/TIEST/TIE/MMSW/MSWM.
Scheduler phase, shell lifetimes, and bonus typography remain provisional.
"""
from dataclasses import dataclass
from flight import signed
from difficulty import parameters

@dataclass
class Mine:
    x:int;y:int;vx:int;vy:int;life:int

class WaveLogic:
    def init_wave_logic(self,progression):
        self.progression=progression;self.wave=1;self.initial_difficulty=0;self.difficulty_ceiling=15;self.restore_every=5;self.wave_size=5;self.bonus_age=0;self.bonus_total=0;self.bonus_shown=0;self.bonus_survivors=0
        self.mines=[];self.bomber_groups=[];self.tie_direction=-1
        self.lander_xmax=0x16;self.lander_yv=0x70;self.lander_shot=0x4a;self.wave_time=30
        self.tie_xv=0x20;self.sw_xv=0x16;self.sw_shot=25;self.sw_ac=0x1f
    def remaining(self):return self.reserve+sum(e.kind!='baiter' for e in self.enemies)
    def begin_bonus(self):
        self.bonus_age=1;self.bonus_shown=0;self.bonus_survivors=sum(h.state!='dead' for h in self.humans)
        self.bonus_total=self.bonus_survivors*100*min(self.wave,5)
        self.enemies.clear();self.shots.clear();self.mines.clear();self.lasers.clear();self.enemy_explosions.clear();self.popups.clear()
        self.events.append('wave_complete')
    def bonus_step(self):
        self.tick+=1;self.bonus_age+=1
        if self.bonus_shown<self.bonus_survivors and (self.bonus_age-2)%4==0:
            self.points(100*min(self.wave,5));self.bonus_shown+=1;self.events.append('bonus')
        if self.bonus_age>=max(2,4*self.bonus_survivors+1)+128:
            if self.bonus_after_death and self.lives<=0:
                self.bonus_age=0;self.bonus_after_death=False;self.done=True
                return
            after_death=self.bonus_after_death
            self.bonus_after_death=False
            self.start_wave(self.wave+1)
            if after_death and self.progression:self.respawn_wait=96
    def start_wave_two(self):
        self.start_wave(2)
    def load_wave_parameters(self,wave):
        p=parameters(wave,self.initial_difficulty,self.difficulty_ceiling)
        for key in ('wave_time','wave_size','lander_xmax','lander_shot','tie_xv','mutant_ry','mutant_xv','mutant_shot','sw_xv','sw_shot','sw_ac','baiter_interval','baiter_shot','baiter_seek'):
            setattr(self,key,p[key])
        self.lander_yv=p['lander_y_hi']*256+p['lander_y_lo'];self.mutant_yv=p['mutant_y_hi']*256+p['mutant_y_lo']
        self.reserve=p['landers'];self.baiter_timer=self.baiter_interval
        return p
    def start_wave(self,wave):
        # PLSTR0/PLRES: reconstruct survivors, preserve score/lives/bombs.
        n=sum(h.state!='dead' for h in self.humans);self.wave=wave;self.bonus_age=0;self.done=False
        if self.restore_every and wave%self.restore_every==0:n=10
        self.enemies.clear();self.humans.clear();self.shots.clear();self.mines.clear();self.lasers.clear();self.enemy_explosions.clear();self.bomber_groups.clear();self.popups.clear()
        self.planet=bool(n);self.terrain_phase='idle';self.terrain_flash=0;self.terrain_burst=0
        self.bgl=0;self.plabx=0x800;self.plax16=0x2000;self.play16=0x8000;self.plaxv=self.playv=self.bgdelt=0;self.direction=1;self.reverse_lock=0;self.last_fire=False;self.terrain.advance(0);self.old_actor_rects=[];self.old_ship_rect=None
        self.hyper_age=self.bomb_flash_ticks=self.bomb_lock=0;self.star_output=None;self.star_erase=None
        self.spawn_timer=1;self.target_cursor=self.walk_cursor=0;self.delta_counter=40
        p=self.load_wave_parameters(wave)
        q=n//4 if n>=8 else 0
        for i in range(4):
            for _ in range(q):self.add_human(i*0x4000)
        for _ in range(n-4*q):self.add_human(None)
        for _ in range(p['pods']):self.spawn_pod()
        for i in range(0,p['bombers'],3):self.spawn_bombers(min(3,p['bombers']-i))
        self.events.append('wave_start')
    def spawn_pod(self):
        from inhabitants import Actor,visible,MASK
        self.rng.rand();x=(self.rng.word()&0x3fff)+0x1000;y=42+(self.rng.lo>>1)
        vx=(self.rng.seed&0x3f)-0x20;vy=(self.rng.lo&0x7f)-0x40
        vy=(vy&~0x20) if vy<0 else vy|0x20
        e=Actor('pod',x&MASK,y<<8,vx=vx,vy=vy,state='drift',appear=47 if visible(x,self.bgl) else 0,wake=0)
        self.enemies.append(e);return e
    def spawn_bombers(self,n):
        from inhabitants import Actor,MASK
        self.tie_direction=-self.tie_direction;group=[]
        # TIEST: squad shares velocity and cruise altitude; world-X spacing uses count*384.
        for i in range(n,0,-1):
            e=Actor('bomber',(self.plabx+0x8000+i*384)&MASK,0x5000,vx=self.tie_xv*self.tie_direction,state='cruise')
            group.append(e);self.enemies.append(e)
        group.reverse() # original slots indexed by countdown, slot zero is last created
        self.bomber_groups.append([group,0x50]);return group
    def bomber_step(self):
        # TIE picks one of four slots each scheduler tick, including empty slots.
        for g in self.bomber_groups:
            a=(self.rng.seed&6)//2
            if a>=len(g[0]):continue
            e=g[0][a]
            if e not in self.enemies:continue
            noise=(self.rng.seed&63)-32;e.frame=max(0,min(3,e.frame+(1 if noise<0 else -1)))
            v=signed(e.vy+noise);e.vy=signed(v-signed((v<<3)&65535,16)//256)
            from inhabitants import visible
            if visible(e.x,self.bgl):
                dy=signed(e.py-self.screen_y,8)
                if dy>=32 or -16<=dy<0:e.vy-=16
                elif dy<=-32 or 0<=dy<=16:e.vy+=16
                if not self.rng.lo&7 and len(self.mines)+len(self.shots)<10:
                    # BOMBST: horizontal velocity zero, signed HSEED*2 in Y; lifetime in eight-tick SHSCAN units.
                    self.mines.append(Mine(e.x,e.y,0,signed(self.rng.hi,8)*2,((self.rng.seed&31)+1)*8));self.events.append('mine')
            else:
                if self.rng.seed<=0x40:g[1]=max(0x40,min(0x68,g[1]+(self.rng.seed&3)-2))
                dy=g[1]-e.py
                if abs(dy)>16:e.vy+=16 if dy<0 else -16
    def release_swarmers(self,e):
        count=min(self.rng.rmax(6),20-sum(a.kind=='swarmer' for a in self.enemies))
        self.spawn_swarmers(e,count)
        self.events.append('swarm_release')
    def spawn_swarmers(self,e,count):
        from inhabitants import Actor
        count=min(count,20-sum(a.kind=='swarmer' for a in self.enemies))
        for _ in range(count):
            # MMSW/RANDV: random initial drift, per-object acceleration,
            # delayed first process wake (zero in an 8-bit DEC timer = 256).
            self.rng.rand();vy=signed(self.rng.seed,8)*2;vx=(self.rng.lo&0x3f)-0x20
            accel=self.rng.lo&self.sw_ac;delay=(self.rng.hi&31) or 256
            a=Actor('swarmer',e.x,e.y,vx=vx,vy=vy,state='seek',wake=self.tick+delay,shot=self.rng.rmax(self.sw_shot))
            a.accel=accel
            # MMSW links each new object at OPTR, not the tail.
            self.enemies.insert(0,a)
    def swarmer(self,e):
        # MSWM: establish a pass, then sleep three ticks before MSWLP.
        if not getattr(e,'started',False):
            e.vx=self.sw_xv if self.plabx>=e.x else -self.sw_xv
            e.started=True;e.wake=self.tick+3;return
        # MSWLP: vertical acceleration, limit, damping and jitter happen
        # even when MSP is about to start another horizontal pass.
        v=max(-512,min(512,signed(e.vy+(e.accel if self.screen_y>e.py else -e.accel))))
        damp=signed(((~v)<<2)>>8,8)
        e.vy=signed(v+damp+(self.rng.seed&31)-16)
        if ((self.plabx-e.x+150*32)&65535)>300*32:
            e.vx=self.sw_xv if self.plabx>=e.x else -self.sw_xv
            e.wake=self.tick+3;return
        # MSWMF/SWBMB: byte countdown; attempt only if moving toward ship.
        e.shot=(e.shot-1)&255
        if not e.shot:
            from inhabitants import Shot,visible
            if visible(e.x,self.bgl) and len(self.shots)+len(self.mines)<20 and not ((self.plabx-e.x)^e.vx)&0x8000:
                # OXV is converted from screen Q8.8 to world Q11.5.
                self.shots.append(Shot(e.x,e.y,e.vx*2,signed(self.screen_y-e.py,8)*8));self.events.append('enemy_fire');self.events.append('enemy_fire:swarmer')
            e.shot=self.rng.rmax(self.sw_shot)
        e.wake=self.tick+3
    def swarm_test(self):
        # Isolated close-range Pod, one laser hit releases a real MMSW group.
        # No modified speeds or fixed swarm count. F3 restores the setup.
        from inhabitants import Actor
        self.start_wave_two();self.enemies.clear();self.reserve=0;self.baiters_enabled=False
        self.bomber_groups.clear();self.shots.clear();self.mines.clear()
        self.enemies.append(Actor('pod',(self.plabx+40*32)&65535,(self.screen_y+1)<<8,state='drift'))
    def mine_step(self):
        from inhabitants import relative
        for m in self.mines:m.x=(m.x+m.vx)&65535;m.y+=m.vy;m.life-=1
        self.mines=[m for m in self.mines if m.life>0 and 42<=m.y>>8<=240 and -16<=relative(m.x,self.bgl)<320]
        # Williams LCOL/COLIDE checks OPTR (enemy objects), not the
        # separate SPTR shell list containing Bomber mines. Lasers pass
        # through mines. Their BKIL collision routine is invoked when a
        # mine strikes the *ship*, and SHSCAN expires them naturally.
        # CBOMB changes PCRAM+$A and +$C on a 3-off / 6-on cycle.
        if self.tick % 9 == 3:
            from assets import LASER_COLORS
            self.mine_cycle_colour = LASER_COLORS[self.rng.seed & 31]
        # Ship contact is resolved by World.hit_test (COLCHK) after enemies,
        # using the original mine picture and invoking the shell kill sequence.
