"""Optional Williams Defender bezel / OS presentation. No game-state dependencies.

Original 292x240 RGB logic frames, audio timing, and AVI capture remain unchanged.
The artwork is applied only *after* the canonical game frame is finished.
"""
from pathlib import Path

GAME_WIDTH, GAME_HEIGHT = 292, 240
BEZEL_WIDTH, BEZEL_HEIGHT = 1920, 1080
# Transparent central artwork opening, measured from supplied PNG.
# Keep the native 292:240 image's aspect ratio within this aperture.
SCREEN_BOUNDS = (397, 91, 1149, 890)
BEZEL_IMAGE = Path(__file__).resolve().parent / 'bezel' / 'defender_divemaster.png'
WINDOW_ICON = Path(__file__).resolve().parent / 'bezel' / 'defender_ship_icon.png'


def contain_rect(container, content):
    """Integer letterbox fit: returns (x,y,width,height) without cropping."""
    cw, ch = container
    w, h = content
    if min(cw, ch, w, h) <= 0:
        raise ValueError('Display dimensions must be positive')
    if cw * h <= ch * w:
        sw = cw
        sh = max(1, cw * h // w)
    else:
        sh = ch
        sw = max(1, ch * w // h)
    return ((cw - sw)//2, (ch - sh)//2, sw, sh)


def nested_screen_rect(display_size):
    """Game rectangle in the displayed bezel, from its source layout bounds."""
    ox, oy, bw, bh = contain_rect(display_size, (BEZEL_WIDTH, BEZEL_HEIGHT))
    sx, sy, sw, sh = SCREEN_BOUNDS
    opening = (ox + sx * bw // BEZEL_WIDTH,
               oy + sy * bh // BEZEL_HEIGHT,
               max(1,sw * bw // BEZEL_WIDTH),
               max(1,sh * bh // BEZEL_HEIGHT))
    ix,iy,iw,ih=contain_rect(opening[2:],(GAME_WIDTH,GAME_HEIGHT))
    return (opening[0]+ix, opening[1]+iy, iw, ih)


class Presentation:
    def __init__(self, pg, scale=3, fullscreen=False):
        self.pg = pg
        self.fullscreen = bool(fullscreen)
        self.bezel = False  # Always off on launch, including fullscreen.
        self.windowed_size = (GAME_WIDTH*scale, GAME_HEIGHT*scale)
        self.plain_size = self.windowed_size
        self.bezel_size = (round(self.windowed_size[1] * BEZEL_WIDTH / BEZEL_HEIGHT), self.windowed_size[1])
        self.screen = None
        self._bezel_image = None
        self._bezel_scaled = None
        self._bezel_scaled_size = None
        self._make_mode()
        pg.display.set_caption('Williams Defender')
        if WINDOW_ICON.is_file():
            pg.display.set_icon(pg.image.load(str(WINDOW_ICON)).convert_alpha())

    def _make_mode(self):
        if self.fullscreen:
            self.screen = self.pg.display.set_mode((0, 0), self.pg.FULLSCREEN)
        else:
            self.screen = self.pg.display.set_mode(self.windowed_size, self.pg.RESIZABLE)
        self._bezel_scaled = None
        self._bezel_scaled_size = None
        return self.screen

    def resize(self, size):
        if self.fullscreen:
            return
        self.windowed_size = (max(292,int(size[0])), max(240,int(size[1])))
        if self.bezel:self.bezel_size=self.windowed_size
        else:self.plain_size=self.windowed_size
        self._make_mode()

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        self._make_mode()

    def toggle_bezel(self):
        self.bezel = not self.bezel
        self.windowed_size = self.bezel_size if self.bezel else self.plain_size
        if not self.fullscreen:
            self._make_mode()
        return self.bezel

    def _get_bezel(self, size):
        if self._bezel_image is None:
            self._bezel_image = self.pg.image.load(str(BEZEL_IMAGE)).convert_alpha()
        if self._bezel_scaled_size != size:
            self._bezel_scaled = self.pg.transform.smoothscale(self._bezel_image,size)
            self._bezel_scaled_size = size
        return self._bezel_scaled

    def present(self, frame):
        """Draw canonical RGB bytes; post-process only the output window."""
        pg = self.pg
        win = self.screen
        ww, hh = win.get_size()
        canvas = pg.image.frombytes(frame, (GAME_WIDTH,GAME_HEIGHT), 'RGB')
        win.fill((0,0,0))
        if not self.bezel:
            x,y,w,h=contain_rect((ww,hh),(GAME_WIDTH,GAME_HEIGHT))
            win.blit(pg.transform.scale(canvas,(w,h)),(x,y))
            return win
        bx, by, bw, bh = contain_rect((ww,hh),(BEZEL_WIDTH,BEZEL_HEIGHT))
        # Preserve the game's native frame aspect inside the artwork opening.
        sx,sy,sw,sh = nested_screen_rect((ww,hh))
        win.blit(pg.transform.scale(canvas,(sw,sh)),(sx,sy))
        win.blit(self._get_bezel((bw,bh)),(bx,by))
        return win
