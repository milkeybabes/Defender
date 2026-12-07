"""BLK71 WVTAB, DEFA7 GETWV/WDELT. Bounds are per byte, not per word."""
# name, max, min, intra delta, inter delta, wave 1..4
ROWS=(
 ('landers',20,0,0,0,15,20,20,20),
 ('bombers',3,0,0,0,0,3,4,5),
 ('pods',6,0,0,0,0,1,3,4),
 ('mutants',10,0,0,0,0,0,0,0),
 ('swarmers',10,0,0,0,0,0,0,0),
 ('wave_time',30,0,0,0,30,25,20,16),
 ('wave_size',5,0,0,0,5,5,5,5),
 ('lander_xmax',0x60,0,3,2,0x16,0x1e,0x26,0x2e),
 ('lander_y_hi',1,0,0,0,0,0,1,1),
 ('lander_y_lo',255,0,16,0,0x70,0xb0,0,0),
 ('lander_shot',0x80,0x10,-4,-2,0x4a,0x3a,0x2a,0x2a),
 ('tie_xv',0x30,0,0,0,0x20,0x28,0x2c,0x30),
 ('mutant_ry',2,0,0,0,1,1,2,2),
 ('mutant_y_hi',1,0,0,0,0,0,1,1),
 ('mutant_y_lo',255,0,8,6,0x62,0xe0,2,0x12),
 ('mutant_xv',0x60,0,8,4,0x0c,0x1c,0x24,0x28),
 ('mutant_shot',255,8,-2,-2,0x2a,0x22,0x1e,0x1c),
 ('sw_xv',0x60,0,8,2,0x16,0x1e,0x20,0x22),
 ('sw_shot',40,10,-2,-1,25,25,25,25),
 ('sw_ac',0x3f,0,0,0,0x1f,0x1f,0x1f,0x3f),
 ('baiter_interval',0xc0,0x18,-12,-4,0xd4,0xc4,0xa4,0x94),
 ('baiter_shot',10,3,-1,-1,15,13,12,10),
 ('baiter_seek',200,40,-12,-8,240,220,200,200),
)
# WDELT checks only upper bound for positive (including zero) deltas,
# and only lower bound for negative ones. Some initial values exceed maxima.
def delta(value,row,inter=False):
    d=row[4 if inter else 3];v=value+d
    return v if 0<=v<=255 and (v>=row[2] if d<0 else v<=row[1]) else value

def parameters(wave,initial=0,ceiling=15):
    if wave<1:raise ValueError('wave must be positive')
    p={r[0]:r[4+min(wave,4)] for r in ROWS}
    for _ in range(min(ceiling,max(0,wave-4)+initial)):
        for r in ROWS:p[r[0]]=delta(p[r[0]],r,True)
    return p

def apply_intra(world):
    for r in ROWS[5:]:
        n=r[0]
        if n.endswith(('_hi','_lo')):
            attr=n[:-3]+'v';shift=8 if n.endswith('_hi') else 0
            old=getattr(world,attr);v=delta((old>>shift)&255,r)
            setattr(world,attr,(old&~(255<<shift))|(v<<shift))
        else:setattr(world,n,delta(getattr(world,n),r))
