"""Classic AVI: uncompressed bottom-up BGR24, mono signed 16-bit PCM.
No external encoder. One video frame per emulated logic tick.
"""
import struct
from pathlib import Path

RATE, SCALE = 3125, 52
LIMIT = 2_000_000_000  # conservative classic AVI compatibility limit

def pack(fmt,*v): return struct.pack('<'+fmt,*v)

class CaptureChannel:
    """Mirror the one DAC playback channel into deterministic PCM per tick."""
    def __init__(self,channel):
        self.channel=channel; self.data=b'';self.pos=0;self.loop=False;self.paused=False;self.volume=1
    def play(self,sound,loops=0,maxtime=0):
        # Mirror pygame's maxtime limit into the AVI PCM recorder. Otherwise
        # preview audio is bounded but recorded audio continues past SNDSEQ.
        self.data=sound.get_raw();self.pos=0;self.loop=loops==-1;self.paused=False
        if maxtime>0:
            limit=max(1,round(maxtime*.001*48000))*2
            self.data=self.data[:limit]
            self.loop=False
        return self.channel.play(sound,loops=loops,maxtime=maxtime)
    def stop(self):self.data=b'';self.pos=0;self.channel.stop()
    def pause(self):self.paused=True;self.channel.pause()
    def unpause(self):self.paused=False;self.channel.unpause()
    def set_volume(self,v):self.volume=v;self.channel.set_volume(v)
    def get_busy(self):return self.channel.get_busy()
    def samples(self,n):
        if self.paused:return bytes(n*2)
        need=n*2;out=bytearray()
        while need and self.data:
            part=self.data[self.pos:self.pos+need];out.extend(part);self.pos+=len(part);need-=len(part)
            if self.pos==len(self.data):
                if self.loop:self.pos=0
                else:self.data=b'';self.pos=0
        out.extend(bytes(need))
        return bytes(out) if self.volume else bytes(n*2)

class AVI:
    def __init__(self,path,w,h,sample_rate=48000):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        self.w=w;self.h=h;self.stride=(w*3+3)&~3;self.framebytes=self.stride*h;self.sr=sample_rate;self.frames=0;self.samples=0;self.idx=[];self.closed=False
        self.f=self.path.open('wb');self.f.write(b'RIFF'+pack('I',0)+b'AVI ')
        self.hdrl=self.begin_list(b'hdrl')
        self.avih=self.chunk(b'avih',bytes(56))
        v=self.begin_list(b'strl');self.vstrh=self.chunk(b'strh',bytes(56))
        self.chunk(b'strf',pack('IiiHHIIiiII',40,w,h,1,24,0,self.framebytes,0,0,0,0));self.end_list(v)
        a=self.begin_list(b'strl');self.astrh=self.chunk(b'strh',bytes(56))
        self.chunk(b'strf',pack('HHIIHH',1,1,self.sr,self.sr*2,2,16));self.end_list(a);self.end_list(self.hdrl)
        self.movi=self.begin_list(b'movi')
    def begin_list(self,tag):
        self.f.write(b'LIST');p=self.f.tell();self.f.write(pack('I',0)+tag);return p
    def patch(self,p,data):
        end=self.f.tell();self.f.seek(p);self.f.write(data);self.f.seek(end)
    def end_list(self,p):self.patch(p,pack('I',self.f.tell()-p-4))
    def chunk(self,tag,data):
        self.f.write(tag+pack('I',len(data)));p=self.f.tell();self.f.write(data)
        if len(data)&1:self.f.write(b'\0')
        return p
    def frame(self,bgr,channel=None):
        if self.closed:return False
        n=((self.frames+1)*self.sr*SCALE//RATE)-self.samples
        if self.f.tell()+self.framebytes+2*n+64+16*(len(self.idx)+2)>LIMIT:
            self.close();return False
        if len(bgr)!=self.w*self.h*3:raise ValueError('Wrong frame size')
        if self.stride!=self.w*3:
            row=self.w*3;bgr=b''.join(bgr[i:i+row]+bytes(self.stride-row) for i in range(0,len(bgr),row))
        for tag,data in ((b'00db',bgr),(b'01wb',channel.samples(n) if channel else bytes(n*2))):
            off=self.f.tell()-(self.movi+4);self.chunk(tag,data);self.idx.append(pack('4sIII',tag,16,off,len(data)))
        self.frames+=1;self.samples+=n;return True
    def close(self):
        if self.closed:return
        self.end_list(self.movi);self.chunk(b'idx1',b''.join(self.idx));self.patch(4,pack('I',self.f.tell()-8))
        self.patch(self.avih,pack('14I',round(1e6*SCALE/RATE),round(self.framebytes*RATE/SCALE)+2*self.sr,0,0x110,self.frames,0,2,self.framebytes,self.w,self.h,0,0,0,0))
        def stream(typ,handler,scale,rate,length,buf,sample,rect):
            return pack('4s4sIHH8I4h',typ,handler,0,0,0,0,scale,rate,0,length,buf,0xffffffff,sample,*rect)
        self.patch(self.vstrh,stream(b'vids',b'DIB ',SCALE,RATE,self.frames,self.framebytes,0,(0,0,self.w,self.h)))
        self.patch(self.astrh,stream(b'auds',b'\0'*4,2,self.sr*2,self.samples,1600,2,(0,0,0,0)))
        self.f.close();self.closed=True
        print(f'AVI saved: {self.path} ({self.frames} frames)')

def rgb_to_bgr(data):
    out=bytearray(data);out[0::3]=data[2::3];out[2::3]=data[0::3];return out
