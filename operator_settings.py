"""Williams Defender operator CMOS adjustments from ROMC8.SRC DEFALT/CSELCT.

The service screen is a Python interface; the stored fields and factory settings
come from the original ROM data.  Scores share the JSON file, not reset by R.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

# ROMC8 DEFALT: REPLAY $0100 (BCD 10,000), NSHIP $03, CSELCT $03,
# GA1 $05, GA2 $15 (BCD 15), GA4 $05, FREEPL $00.
FACTORY = dict(bonus_ship_level=10000, number_of_ships=3,
               coinage_select=3, initial_difficulty=5,
               difficulty_ceiling=15, restore_wave=5, free_play=False)
# ROMC8 CSELCT: SLOT1M SLOT2M SLOT3M CUNITC CUNITB MINUNT
COINAGE = ((1,4,1,2,4,0), (6,0,1,1,0,0),
           (1,4,1,1,0,0), (1,16,6,2,0,0),
           (1,4,1,2,0,0), (1,0,4,1,0,0),
           (1,0,2,1,0,0), (1,0,2,2,0,0))
FIELDS = (
    ('bonus_ship_level','BONUS SHIP LEVEL',1000,100000,1000),
    ('number_of_ships','NUMBER OF SHIPS',1,9,1),
    ('coinage_select','COINAGE SELECT',1,8,1),
    ('initial_difficulty','INITIAL DIFFICULTY',0,99,1),
    ('difficulty_ceiling','DIFFICULTY CEILING',0,99,1),
    ('restore_wave','RESTORE WAVE',0,99,1),
    ('free_play','FREE PLAY',0,1,1),
)

def should_open_menu(key, open_key, *, title_active, title_requested,
                     score_entry_active, paused=False):
    """Gate operator entry to the real, playable attract-screen key path."""
    return (key == open_key and bool(title_active) and bool(title_requested)
            and not score_entry_active and not paused)

def validate(value):
    if not isinstance(value,dict):raise ValueError('invalid operator_settings section')
    result = dict(FACTORY)
    for key,_,low,high,step in FIELDS:
        if key not in value:continue
        v=value[key]
        if key=='free_play':
            if type(v) is not bool:raise ValueError('free_play must be true or false')
        elif type(v) is not int or not low<=v<=high or v%step:
            raise ValueError(f'invalid operator setting {key}')
        result[key]=v
    return result

def load(path):
    path=Path(path)
    try:
        with path.open('r',encoding='utf-8') as f:data=json.load(f)
    except FileNotFoundError:return dict(FACTORY)
    except (OSError,UnicodeError,json.JSONDecodeError) as e:
        raise ValueError(f'cannot read settings JSON: {e}') from e
    if not isinstance(data,dict) or data.get('schema_version')!=1:
        raise ValueError('unsupported settings JSON version')
    return validate(data.get('operator_settings',{}))

def save(path,settings):
    """Atomic write; retain Hall of Fame, never overwrite malformed JSON."""
    from high_scores import DEFAULT_SCORES
    from score_storage import _validate_rows
    path=Path(path);settings=validate(settings)
    try:
        with path.open('r',encoding='utf-8') as f:data=json.load(f)
    except FileNotFoundError:
        data={'schema_version':1,'high_scores':{
            'today':[list(r) for r in DEFAULT_SCORES],
            'all_time':[list(r) for r in DEFAULT_SCORES]}}
    if not isinstance(data,dict) or data.get('schema_version')!=1:
        raise ValueError('unrecognized existing settings JSON, refusing to overwrite')
    hs=data.get('high_scores')
    if not isinstance(hs,dict):raise ValueError('missing high-score tables, refusing to overwrite')
    _validate_rows(hs.get('today'));_validate_rows(hs.get('all_time'))
    data['operator_settings']=settings
    temp=None
    try:
        with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=path.parent,
                                         prefix='.defender_operator_',suffix='.tmp',delete=False) as f:
            temp=Path(f.name);json.dump(data,f,indent=2,ensure_ascii=True)
            f.write('\n');f.flush();os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        if temp is not None:temp.unlink(missing_ok=True)

def format_value(key,value):
    if key=='bonus_ship_level':return str(value)
    if key=='free_play':return 'YES' if value else 'NO'
    return str(value)

def screen(settings,selected=0,confirm_reset=False,warning=''):
    """Service display using existing Williams font; never overlays gameplay."""
    from render import Frame
    from assets import PALETTE
    from williams_font import draw_text,draw_center
    f=Frame();p=list(PALETTE);p[1]=0x3f;p[5]=0xff
    draw_center(f,'OPERATOR ADJUSTMENTS',20,1)
    for i,(key,label,_,_,_) in enumerate(FIELDS):
        y=49+i*19
        ink=5 if i==selected else 1
        draw_text(f,label,15,y,ink,spacing=1)
        draw_text(f,format_value(key,settings[key]),237,y,ink,spacing=1)
        if i==selected:draw_text(f,'>',5,y,5)
    draw_center(f,'A Z SELECT  LEFT RIGHT CHANGE',193,1)
    draw_center(f,'F1 EXIT    R FACTORY RESET',207,1)
    if confirm_reset:draw_center(f,'PRESS R AGAIN TO RESET',224,5)
    elif warning:draw_center(f,'SETTINGS NOT SAVED',224,5)
    return f.rgb(p)

class OperatorMenu:
    def __init__(self,settings,path,save_enabled=True):
        self.settings=dict(settings);self.path=Path(path);self.selected=0
        self.confirm_reset=False;self.warning='';self.save_enabled=save_enabled
    def move(self,direction):
        self.selected=(self.selected+direction)%len(FIELDS)
        self.confirm_reset=False
    def change(self,direction):
        key,_,low,high,step=FIELDS[self.selected]
        old=self.settings[key]
        new=not old if key=='free_play' else min(high,max(low,old+direction*step))
        self.confirm_reset=False
        if new==old:return
        candidate=dict(self.settings);candidate[key]=new
        try:
            if self.save_enabled:save(self.path,candidate)
        except (OSError,ValueError) as e:
            self.warning=str(e);return
        self.settings=candidate;self.warning=''
    def reset(self):
        if not self.confirm_reset:
            self.confirm_reset=True;return False
        try:
            if self.save_enabled:save(self.path,FACTORY)
        except (OSError,ValueError) as e:
            self.warning=str(e);self.confirm_reset=False;return False
        self.settings=dict(FACTORY);self.warning='';self.confirm_reset=False
        return True
    def render(self):return screen(self.settings,self.selected,self.confirm_reset,self.warning)
