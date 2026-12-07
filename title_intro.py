"""Native decoder for Williams Defender title data (AMODE1.SRC DEFDAT/DEFNNN).

Used by attract_mode.py. The older title_rgb() single-page preview is retained
only for backward-compatible regression testing and is not launched in V19.
"""
from functools import lru_cache
from render import Frame
from assets import PALETTE
from render import W,H

COMPRESSED_LOGO=bytes.fromhex("""
10d1bd29c29c29cbeac28c29c2810d10c28d29c29c29cbea42942942810c3f29c294c29c29c18da4294294293f3e2942
a4294c29c18da42a4294293e3db6b4a24a17ca16c19cb4a7a4b17a7a3d3cb6b4b171816b16c1aca4b6b4a24a6b3c2fb6
b4296285c285c1aca4b6b42862a2f2eb618429628e28e2a4b7b42862a2e2db7b4296284e28e2b4b6b4296292e2cb7b52
96284e28eb41a4b7b4286292e1fb7b5b24b16d1814eb5194b7b41817292d1eb14b4b25b16db15eb51a4b6184b24b4182
c1db14b518171816d1814eb6194b61841824b4181f1c385384b16e2bcb61943842b4184181ef394385b16e2bcb718438
4384b6181ce3953841816d38cbc61942b5384b618fd395385b51f38cbd61842a6385b618ed3853941851f38cbd7b4291
42b5187bdc2151f34c7e306cc2142c34c7e107c135cc2142c34c7f106c135cc135c152c34c7f15c27d34c15c17cc36c3
5c142d34c71c14c26e34d14e15cc36c35c142d34c71c14c251c27d14f14c
""")

@lru_cache(maxsize=1)
def logo_bytes():
    """DEFX1..DEFX8 with 6809's signed DEC/BMI branch and PIX carry state."""
    image=bytearray(60*24)
    ptr=0; length=0; pix=0
    for byte in COMPRESSED_LOGO:
        for n in (byte>>4,byte&15):
            if not n&0x0c:
                length=((length+n)*4)&255
                continue
            length=(length+(n&3))&255
            color=(0x22,0xcc,0x00)[(n>>2)-1]
            if ptr>=len(image):ptr+=1-len(image)
            if pix:
                image[ptr]=(image[ptr]&0xf0)|(color&15)
                ptr+=24
                length=(length-1)&255
                if length>=128:
                    pix=0;length=0
                    continue
            else:
                pix=(~pix)&255
            while True:
                image[ptr]=color
                length=(length-1)&255
                if length>=128:
                    break
                ptr+=24
                length=(length-1)&255
                if length>=128:
                    pix=0
                    break
            length=0
    return bytes(image)

# Compact uppercase pixel font for non-logo title captions.
FONT = {
'A':('01110','10001','10001','11111','10001','10001','10001'),
'B':('11110','10001','10001','11110','10001','10001','11110'),
'C':('01111','10000','10000','10000','10000','10000','01111'),
'D':('11110','10001','10001','10001','10001','10001','11110'),
'E':('11111','10000','10000','11110','10000','10000','11111'),
'F':('11111','10000','10000','11110','10000','10000','10000'),
'G':('01111','10000','10000','10111','10001','10001','01110'),
'H':('10001','10001','10001','11111','10001','10001','10001'),
'I':('11111','00100','00100','00100','00100','00100','11111'),
'J':('00111','00010','00010','00010','10010','10010','01100'),
'K':('10001','10010','10100','11000','10100','10010','10001'),
'L':('10000','10000','10000','10000','10000','10000','11111'),
'M':('10001','11011','10101','10101','10001','10001','10001'),
'N':('10001','11001','10101','10011','10001','10001','10001'),
'O':('01110','10001','10001','10001','10001','10001','01110'),
'P':('11110','10001','10001','11110','10000','10000','10000'),
'R':('11110','10001','10001','11110','10100','10010','10001'),
'S':('01111','10000','10000','01110','00001','00001','11110'),
'T':('11111','00100','00100','00100','00100','00100','00100'),
'U':('10001','10001','10001','10001','10001','10001','01110'),
'V':('10001','10001','10001','10001','10001','01010','00100'),
'W':('10001','10001','10001','10101','10101','10101','01010'),
'Y':('10001','10001','01010','00100','00100','00100','00100'),
'0':('01110','10011','10101','10101','11001','10001','01110'),
'1':('00100','01100','00100','00100','00100','00100','01110'),
'2':('01110','10001','00001','00110','01000','10000','11111'),
'8':('01110','10001','10001','01110','10001','10001','01110'),
'9':('01110','10001','10001','01111','00001','00001','11110'),
' ':('00000',)*7,
'.':('00000','00000','00000','00000','00000','00110','00110'),
}

def caption(frame, txt, y, color=9):
    x=(312-len(txt)*6)//2
    for c in txt:
        pat=FONT.get(c, FONT[' '])
        for yy,line in enumerate(pat):
            for xx,v in enumerate(line):
                if v=='1':frame.pixel(x+xx,y+yy,color)
        x+=6

def title_rgb(ticks, total=320):
    """Intro frames in original 292x240 raster, press Enter/F3 to skip."""
    f=Frame()
    palette=list(PALETTE)
    palette[2]=0x81 # DEFBLK SHADOW in Williams title palette
    palette[12]=0x17 # warm-orange lettering; final palette tuning remains
    caption(f,'WILLIAMS ELECTRONICS',53,9)
    if ticks>=24:caption(f,'PRESENTS',70,9)
    # 6809 AMODE1 DEFEND waits $30 ticks, then exposes 15 separate 4-column
    # blocks of the original $3C x $18 packed logo, each with APVCT.
    blocks=max(0,min(15,1+(ticks-48)//4)) if ticks>=48 else 0
    data=logo_bytes()
    for b in range(blocks):
        f.packed(96+b*8,136,4,24,data[b*4*24:(b+1)*4*24])
    if ticks>=142:
        caption(f,'COPYRIGHT 1980',192,9)
    if ticks>=170 and ticks//30%2==0:
        caption(f,'PRESS ENTER TO START',220,9)
    return f.rgb(palette)
