"""Williams Defender 6809 source sound-sequence tables, ROM-free data.

Faithful translation of the main game's DEFA7/DEFB6 SNDPRI, SNDLD,
SNDSEQ and named command tables (the 6808 routines live in VSNDRM1.SRC). Sound entries store repeat count, 16-ms period
and decoded 6808 command code. Source command intervals are hexadecimal.

Includes a separate terrain_flash alias for the original repeated AHSND
requests in TBLP0; no new Williams sound command is invented.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Sequence:
    priority:int
    slots:tuple[tuple[int,int,int],...]

# Source FCB is PRI + N*(REPCNT, SNDTMR, SND#) + trailing 0.
# Every number here is intentionally decoded from the original HEX bytes.
SEQUENCES={
    'coin': Sequence(0xFF,((1,0x18,0x19),)),
    'extra_life':Sequence(0xFF,((1,0x20,0x1E),)),
    'death':Sequence(0xF0,((2,0x08,0x11),(1,0x20,0x17))),
    'start_one':Sequence(0xF0,((1,0x40,0x0A),)),
    'start_two':Sequence(0xF0,((1,0x10,0x0B),)),
    # DEFB6 TBLP0: one AHSND for each of the 16 lightning flashes,
    # *before* DEFA7 TBSND runs at the end of the barrage.
    'terrain_flash':Sequence(0xE0,((1,0x18,0x11),)),
    'terrain_end':Sequence(0xE8,((1,0x04,0x14),(2,0x06,0x11),(2,0x0A,0x17))),
    'smart_bomb':Sequence(0xE8,((6,0x04,0x11),(1,0x10,0x17))),
    'catch':Sequence(0xE0,((3,0x0A,0x08),)),
    'rescue':Sequence(0xE0,((1,0x18,0x1F),)),
    'human_hit':Sequence(0xE0,((1,0x18,0x11),)),
    'fall':Sequence(0xD8,((1,0x10,0x1A),)),
    'appear':Sequence(0xD0,((1,0x30,0x15),)),
    'enemy_hit:pod':Sequence(0xD0,((1,0x10,0x05),)),
    'enemy_hit:mutant':Sequence(0xD0,((1,0x08,0x17),)),
    'enemy_hit:baiter':Sequence(0xD0,((1,0x08,0x07),)),
    'enemy_hit:bomber':Sequence(0xD0,((1,0x0A,0x01),)),
    'enemy_hit:lander':Sequence(0xD0,((1,0x0A,0x06),)),
    'abduct':Sequence(0xD0,((1,0x10,0x0B),)),
    'absorb':Sequence(0xC8,((10,0x01,0x0E),)),
    'enemy_hit:swarmer':Sequence(0xC0,((1,0x08,0x07),)),
    'laser':Sequence(0xC0,((1,0x30,0x14),)),
    'grab':Sequence(0xC0,((1,0x20,0x18),)),
    'enemy_fire:lander':Sequence(0xC0,((1,0x08,0x03),)),
    'enemy_fire:baiter':Sequence(0xC0,((1,0x08,0x03),)),
    'enemy_fire:mutant':Sequence(0xC0,((1,0x30,0x09),)),
    'enemy_fire:swarmer':Sequence(0xC0,((1,0x18,0x0C),)),
}

def ticks_for(name):
    return sum(n*t for n,t,_ in SEQUENCES[name].slots)

class Sequencer:
    """Main-CPU sound dispatcher, exact priority/repetition ordering.

    request() accepts equal-or-higher priority. tick() advances ONE original
    16-ms SNDSEQ period. Physical sound-board DAC output is not rendered here.
    """
    def __init__(self,emit):self.emit=emit;self.reset()
    def reset(self):
        self.priority=0;self.current=None;self.sequence=();self.slot=-1
        self.repeat=1;self.timer=0
    def request(self,name):
        new=SEQUENCES[name]
        if new.priority<self.priority:return False
        self.priority=new.priority;self.current=name;self.sequence=new.slots
        self.slot=-1;self.repeat=1;self.timer=1
        return True
    def tick(self):
        if not self.timer:return None
        self.timer-=1
        if self.timer:return None
        self.repeat-=1
        if self.repeat==0:
            self.slot+=1
            if self.slot>=len(self.sequence):self.reset();return None
            self.repeat=self.sequence[self.slot][0]
        _,self.timer,cmd=self.sequence[self.slot]
        self.emit(cmd)
        return cmd
