"""Defender Red Label HALLOF/HOFUD/HOFAS high-score entry state.

Persistent CMOS-style tables are stored in a separate JSON adapter.
The source compares the eighth Today's score, enters Player 1 then Player 2,
and inserts a result independently into Today's and All-Time lists.
"""
from dataclasses import dataclass
from pathlib import Path
import sys
from score_storage import load_tables, save_tables

DEFAULT_SCORES = (
    ('DRJ', 21270), ('SAM', 18315), ('LED', 15920), ('PGD', 14285),
    ('CRB', 12520), ('MRS', 11035), ('SSR', 8265), ('TMH', 6010),
)
# HOFUD wraps '@' (blank) -> A..Z -> '@'.
ALPHABET = ' ABCDEFGHIJKLMNOPQRSTUVWXYZ'

@dataclass
class Entry:
    player: int
    score: int
    initials: list
    index: int = 0
    elapsed: int = 0
    remaining: int = 40 * 60
    previous_fire: bool = False
    direction: int = 0
    delay: int = 0
    repeat: int = 55

    @property
    def name(self):
        return ''.join(self.initials).replace(' ', ' ')

class HighScores:
    def __init__(self, today=None, all_time=None, storage_path=None):
        self.today = list(today if today is not None else DEFAULT_SCORES)
        self.all_time = list(all_time if all_time is not None else DEFAULT_SCORES)
        self.storage_path = Path(storage_path) if storage_path is not None else None
        self.pending = []
        self.current = None
        self.completed = False

    @classmethod
    def from_file(cls, path):
        try:
            tables = load_tables(path)
        except (OSError, ValueError) as e:
            print(f"Defender: could not load high scores from {path}: {e}; using defaults (file not modified)", file=sys.stderr)
            return cls(storage_path=None)  # Do not overwrite an unreadable file.
        if tables is None:
            return cls(storage_path=path)
        return cls(*tables, storage_path=path)

    def _persist(self):
        if self.storage_path is not None:
            try:
                save_tables(self.storage_path, self.today, self.all_time)
            except (OSError, ValueError, TypeError) as e:
                print(f"Defender: could not save high scores to {self.storage_path}: {e}", file=sys.stderr)

    def begin(self, players):
        """Queue only players strictly above eighth Today's score, in player order."""
        self.pending = [(i+1, int(w.score)) for i,w in enumerate(players)
                        if int(w.score)>self.today[-1][1]]
        self.current = None
        self.completed = False
        self._next()
        return self.current is not None

    def _next(self):
        self.current = None
        while self.pending:
            player,score=self.pending.pop(0)
            # The original checks Today's table again for P2 (which might
            # have changed after P1 was inserted).
            if score>self.today[-1][1]:
                self.current=Entry(player,score,['A',' ',' '])
                return
        self.completed=True

    @staticmethod
    def _insert(table, score, name):
        if score<=table[-1][1]:return
        table.append((name,score))
        table.sort(key=lambda item:item[1],reverse=True)
        del table[8:]

    def accept(self):
        e=self.current
        if e is None:return
        e.index+=1
        e.remaining=20*60  # HALL5 sets STALT to 20 seconds after FIRE.
        e.previous_fire=True
        e.direction=0
        if e.index>=3:self.finish()

    def finish(self):
        e=self.current
        if e is None:return
        self._insert(self.today,e.score,e.name)
        self._insert(self.all_time,e.score,e.name)
        self._persist()  # Save P1 before P2 initials, and also on timeout.
        self._next()

    def step(self,up=False,down=False,fire=False):
        e=self.current
        if e is None:return
        e.elapsed+=1
        e.remaining-=1
        if e.remaining<=0:
            self.finish();return
        direction=1 if up and not down else -1 if down and not up else 0
        if direction==0:
            e.direction=0;e.delay=0
        else:
            if direction!=e.direction:
                e.direction=direction;e.delay=2;e.repeat=55
            else:
                e.delay-=1
            if e.delay<=0:
                ch=e.initials[e.index]
                e.initials[e.index]=ALPHABET[(ALPHABET.index(ch)+direction)%len(ALPHABET)]
                e.repeat=e.repeat//2+5
                e.delay=e.repeat
        # Fire is confirmed on press after a release. Avoid accepting three
        # letters from one held button. The original HALL4 waits for release.
        if fire and not e.previous_fire:
            self.accept()
        if self.current is e:
            e.previous_fire=bool(fire)
        elif self.current is not None:
            self.current.previous_fire=bool(fire)


def high_score_rgb(entry, credits=0):
    """292x240 arcade raster, original proportional glyphs, no modern overlays."""
    from render import Frame
    from assets import PALETTE
    from williams_font import draw_text, draw_center
    f=Frame();p=list(PALETTE)
    p[1]=0xC7  # Magenta MAME screen reference; colour register is independent.
    draw_center(f,'PLAYER ONE' if entry.player==1 else 'PLAYER TWO',56,1)
    draw_text(f,'YOU HAVE QUALIFIED FOR',40,88,1,spacing=2)
    draw_text(f,'THE DEFENDER HALL OF FAME',40,98,1,spacing=2)
    draw_text(f,'SELECT INITIALS WITH UP DOWN STICK',40,118,1,spacing=2)
    draw_text(f,'PRESS FIRE TO ENTER INITIAL',40,139,1,spacing=2)
    x0=142;y0=173
    for i,ch in enumerate(entry.initials):
        if ch!=' ':draw_text(f,ch,x0+i*13,y0,1,spacing=2)
        # HOFUL: three underlines, active one blinks; $D is the blink colour.
        if i!=entry.index or (entry.elapsed//15)%2==0:
            for x in range(x0-2+i*13,x0+7+i*13):f.pixel(x,185,1)
    if credits>0:draw_text(f,f'CREDITS: {credits}',80,229,1,spacing=2)
    return f.rgb(p)
