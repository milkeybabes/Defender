"""F2 cabinet-style sound laboratory. MAME reference WAVs NEVER loaded by game.

Supports A/B auditions of the approved V07 sounds and candidate source-driven
6808 GWAVE translation. Missing commands are shown explicitly, not silently
substituted with invented tones.
"""
from williams_sound import SOURCE_NAMES,VECTORS
from williams_sound_cycles import gwave
from williams_shared_gwave import defender_gwave
from audio import death_sound, RATE
from measured_native_sfx import pcm as measured_pcm, MEASURED_CODES
from defender_full_audio import pcm as defender_pcm, status as defender_status
from defender_runtime_audio import FINITE_GAME_COMMANDS, SOURCE_PREVIEW_LIMITS, sound_bytes

SOURCE_TICKS={
 1:10,3:8,5:16,6:10,7:8,8:10,9:48,10:64,11:16,12:24,
 14:1,17:8,20:48,21:48,22:0,23:32,24:32,25:24,
 26:16,27:0,28:0,30:32,31:24,
}
LEGACY_KEYS={6:'terrain', 17:'terrain', 20:'laser',21:'appear',22:'thrust',23:'death'}

class SoundLab:
    def __init__(self, sound_factory, channel, baseline):
        self.make_sound=sound_factory
        self.channel=channel
        self.baseline=baseline
        self.current=10
        self.mode='Defender 6808' # full ROM-derived command coverage; preserves V07 approved effects
        self.open=False
        self.game_window=True  # reproduce 6809 SNDSEQ interruption, not standalone DAC tails
        self.last=''
        self.cache={}
    def begin(self):
        self.channel.stop();self.open=True;self.last='Select a command, then Enter to audition'
    def close(self):
        self.channel.stop();self.open=False
    def move(self,d):
        self.current=(self.current-1+d)%31+1
        self.last=''
    def toggle(self):
        self.mode={'Defender 6808':'Measured','Measured':'Robotron core','Robotron core':'V12','V12':'V07','V07':'Defender 6808'}[self.mode]
        self.last=f'Audition source: {self.mode}'
    def toggle_window(self):
        self.game_window=not self.game_window
        self.last='6809 command window: '+('ON' if self.game_window else 'OFF (full raw DAC)')

    def pcm(self,number):
        if self.mode=='Robotron core' and number not in VECTORS:return None
        if self.mode=='Measured' and number not in MEASURED_CODES:return None
        if self.mode=='V12' and number not in VECTORS and number != 23:return None
        cachekey=(self.mode,number)
        if cachekey not in self.cache:
            if self.mode=='V12' and number==23:
                # Williams PDSND uses CANNON (command 17) after two lightning
                # stages. Reuse only the existing *native* cannon synthesis.
                death=death_sound()
                cannon=death[4*round(RATE*8/(3125/52)):]
                pcm=cannon
            else:pcm=(sound_bytes(number,SOURCE_TICKS.get(number,16)) if self.mode=='Defender 6808' else measured_pcm(number) if self.mode=='Measured' else defender_gwave(number) if self.mode=='Robotron core' else gwave(number,limit=3.4))
            self.cache[cachekey]=self.make_sound(buffer=pcm)
        return self.cache[cachekey]
    def audition(self):
        # Some controls (e.g. background start/end and organ tune) require sound
        # board state and cannot be replayed as single isolated DAC effects.
        self.channel.stop()
        code=self.current
        if self.mode=='Defender 6808' and code in (0x13,0x1b,0x1c):
            self.last=f'${code:02X}: control/state command; requires a following board command (no standalone sample)'
            return False
        if self.mode=='V07':sound=self.baseline.get(LEGACY_KEYS.get(code,''))
        else:sound=self.pcm(code)
        if sound is None:
            self.last='No native generator for this command in the selected mode'
            return False
        ticks=SOURCE_TICKS.get(code)
        # Original SNDSEQ triggers the next command when this window expires.
        # A standalone F2 audition must not play long DAC tails indefinitely.
        # Unsupported/continuous commands remain ungated.
        milliseconds=round(ticks*16) if self.game_window and ticks and ticks>0 else 0
        # The 6809 scheduler window is not an automatic 6808 DAC stop.
        # Gameplay lets these finite humanoid sounds finish naturally unless
        # another command interrupts them. Keep F2 consistent with gameplay.
        if self.mode=='Defender 6808' and (code in FINITE_GAME_COMMANDS or code in SOURCE_PREVIEW_LIMITS):
            milliseconds=0
        self.channel.play(sound,maxtime=milliseconds) if milliseconds else self.channel.play(sound)
        self.last=(f'${code:02X} {self.mode}: '+(f'{milliseconds}ms 6809 game window' if milliseconds else 'ungated native DAC buffer'))
        if self.mode=='Defender 6808':self.last+=' | '+defender_status(code)
        if code==10:self.last+=' (one-player command, NOT complete boot)'  
        return True
    def draw(self,pg,screen):
        w,h=screen.get_size();panel=pg.Surface((w,h),pg.SRCALPHA)
        panel.fill((4,8,18,245));screen.blit(panel,(0,0))
        fs=max(17,min(29,w//45));font=pg.font.SysFont('consolas',fs)
        small=pg.font.SysFont('consolas',max(14,fs*3//4))
        def label(msg,x,y,col=(211,224,250),face=None):
            screen.blit((face or font).render(msg,True,col),(x,y))
        x=max(16,w//10);y=max(12,h//12)
        label('DEFENDER  /  F2 SOUND TEST',x,y,(255,204,78))
        label('ESC or F2 = resume    UP/DOWN = select   ENTER = play',x,y+fs*2,face=small)
        label('TAB = Defender / Measured / Robotron / V12 / V07    SPACE = stop    G = gate/full',x,y+fs*3,face=small)
        label('Reference WAVs are OFFLINE comparison data ONLY',x,y+fs*4,(174,205,223),small)
        label('Generator: '+self.mode+'  |  6809 window: '+('ON' if self.game_window else 'OFF'),x,y+fs*6,(118,221,190))
        start=max(1,min(31-10,self.current-5))
        yy=y+fs*8
        for i in range(start,min(32,start+11)):
            prefix='> ' if i==self.current else '  '
            text=f'{prefix}${i:02X}  {SOURCE_NAMES[i]}'
            col=(255,224,129) if i==self.current else (180,198,219)
            label(text,x,yy+(i-start)*fs,col)
        footy=min(h-fs*4, yy+fs*12)
        if self.current in SOURCE_TICKS:
            label(f'6809 SNDSEQ window: {SOURCE_TICKS[self.current]*16} ms (not standalone DAC duration)',x,footy,(156,180,219),small)
        label(self.last[:115],x,min(h-fs*2,footy+fs),(233,216,150),small)
