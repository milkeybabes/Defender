"""Native PLSAV/PLRES player-world record, independent of live actor identities.
DEFA7.SRC: PLEND, PLSAV, PLRES, RSW0, RSCZX, TIER, PLSTR0/PLS01.
"""
from dataclasses import dataclass
from collections import Counter

PARAMETERS = ('wave_time','wave_size','lander_xmax','lander_yv','lander_shot',
              'tie_xv','mutant_ry','mutant_yv','mutant_xv','mutant_shot',
              'sw_xv','sw_shot','sw_ac','baiter_interval','baiter_shot','baiter_seek')

@dataclass(frozen=True)
class WorldSave:
    wave: int
    humans: int
    landers: int
    bombers: int
    pods: int
    mutants: int
    swarmers: int
    parameters: tuple

    @property
    def remaining(self):
        return self.landers+self.bombers+self.pods+self.mutants+self.swarmers

    @classmethod
    def capture(cls,w):
        c=Counter(a.kind for a in w.enemies)
        return cls(w.wave,sum(h.state!='dead' for h in w.humans),
                   w.reserve+c['lander'],c['bomber'],c['pod'],c['mutant'],c['swarmer'],
                   tuple(getattr(w,k) for k in PARAMETERS))

    def restore(self,w):
        from inhabitants import Actor, in_active, visible
        w.wave=self.wave;w.reserve=self.landers
        for k,v in zip(PARAMETERS,self.parameters):setattr(w,k,v)
        w.planet=bool(self.humans)
        # ASTST: two per quadrant when 8-10 survive; random remainder.
        q=self.humans//4 if self.humans>=8 else 0
        for i in range(4):
            for _ in range(q):w.add_human(i*0x4000)
        for _ in range(self.humans-4*q):w.add_human(None)
        # RSW0: recreate Swarmers in groups of up to six around phony objects.
        # The low byte of the original RAND caller's D register is not yet traced.
        for i in range(0,self.swarmers,6):
            y=(42+(w.rng.seed>>1))<<8
            a=w.rng.rand();x=(w.bgl+((0x80+(a&0x3f))<<8)+w.rng.hi)&65535
            w.spawn_swarmers(Actor('pod',x,y),min(6,self.swarmers-i))
        # SCZST: place restored Mutants outside the player's 600-pixel region.
        for _ in range(self.mutants):
            w.rng.rand();x=w.rng.word();left=(w.bgl-300*32)&65535
            if ((x-left)&65535)<600*32:x=(x+0x8000)&65535
            e=Actor('mutant',x,(42+(w.rng.seed>>1))<<8,state='seek',
                    shot=w.rng.rmax(w.mutant_shot),wake=w.tick+1,
                    appear=47 if visible(x,w.bgl) else 0,active=in_active(x,w.bgl))
            w.enemies.append(e)
        for _ in range(self.pods):w.spawn_pod()
        for i in range(0,self.bombers,3):w.spawn_bombers(min(3,self.bombers-i))
        w.baiter_timer=w.baiter_interval;w.spawn_timer=1;w.delta_counter=40
        w.exec_phase=(w.tick+1)%15
        w.events.append('respawn')
