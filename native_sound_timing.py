"""Optional native-only Williams Defender sound timing scheduler.

DOES NOT LOAD MAME REFERENCE WAVS.  Existing audio.py synthesizer is untouched.
DEFA7.SRC SNDLD accepts events with equal-or-higher priority and SNDSEQ
advances its repeat / timer / command sequence every 16 ms.

The Python port has some composite pre-rendered native DAC effects. Their source
command sequences have known total windows, rather than being allowed to run
for the full synthesized raw-buffer length (e.g. LASER = 9.82 seconds raw).

This is an explicitly optional timing EXPERIMENT; not validated by ear.
"""
from dataclasses import dataclass
from measured_native_sfx import EVENTS as VERIFIED_EVENTS

FRAME_SECONDS=52/3125             # Williams game frame ~60.096 Hz
SND_TICK=.016                     # Main 6809 SNDSEQ interrupt

@dataclass(frozen=True)
class Event:
    name:str
    priority:int
    ticks:int

# Durations are complete source SNDSEQ command SEQUENCES, not raw PCM buffer time.
COMMANDS={
    'death':Event('death',0xF0,8*2+32),          # PDSND: 11 8, 11 8, 17 32
    'smart_bomb':Event('smart_bomb',0xE8,4*6+16), # SBSND
    'terrain_end':Event('terrain_end',0xE8,4+6*2+10*2), # TBSND
    'terrain_flash':Event('terrain_flash',0xE0,24), # AHSND / LITE
    'appear':Event('appear',0xD0,48),          # APSND
    'laser':Event('laser',0xC0,48),            # LASSND
}
for name,(code,priority,ticks) in VERIFIED_EVENTS.items():
    COMMANDS[name] = Event(name,priority,ticks)

class NativeTiming:
    """One physical sound-board voice, priorities, timed windows, idle thrust."""
    def __init__(self,channel,sounds):
        self.channel=channel
        self.sounds=sounds
        self.clock=0.0
        self.current=None
        self.until=0.0
        self.thrusting=False

    def reset(self):
        self.channel.stop();self.clock=0.;self.current=None;self.until=0.;self.thrusting=False

    def trigger(self,command):
        evt=COMMANDS[command]
        if self.current is not None and self.current!='thrust' and self.clock < self.until:
            active=COMMANDS.get(self.current)
            if active is not None and active.priority>evt.priority:
                return False
        # This is an original native generated PCM buffer, not a MAME capture.
        key=('measured_%02X'%VERIFIED_EVENTS[command][0] if command in VERIFIED_EVENTS
             else 'terrain_end' if command=='terrain_end' else 'terrain' if command=='terrain_flash' else command)
        self.channel.play(self.sounds[key],maxtime=round(evt.ticks*SND_TICK*1000))
        self.current=command;self.until=self.clock+evt.ticks*SND_TICK
        return True

    def tick(self,events,fire,thrust,alive=True):
        self.clock+=FRAME_SECONDS
        if self.current not in (None,'thrust') and self.clock>=self.until:
            self.channel.stop();self.current=None
        incoming=[]
        if 'death' in events:incoming.append('death')
        if 'smart_bomb' in events:incoming.append('smart_bomb')
        if 'terrain_end' in events:incoming.append('terrain_end')
        if 'terrain_flash' in events:incoming.append('terrain_flash')
        if 'appear' in events:incoming.append('appear')
        if fire:incoming.append('laser')
        for name in events:
            if name in VERIFIED_EVENTS:incoming.append(name)
        if incoming:
            incoming.sort(key=lambda x:COMMANDS[x].priority,reverse=True)
            self.trigger(incoming[0])
        if self.current=='thrust' and (not thrust or not alive):
            self.channel.stop();self.current=None
        if self.current is None and thrust and alive:
            self.channel.play(self.sounds['thrust'],loops=-1)
            self.current='thrust'
        return self.current
