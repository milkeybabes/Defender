# Life on the 256-byte planet

The stage-one implementation uses the common native object representation in `inhabitants.py`; it does not simulate processor instructions or memory banks. Original bitmap columns and both nibble alignments are in `inhabitants_art.py`.

## Source map

| Source | Original labels | Native implementation |
|---|---|---|
| [PHR6.SRC](https://github.com/historicalsource/defender/blob/main/PHR6.SRC) | OLIST, OSIZE, OX16, OY16, OXV, OYV, TLIST | Actor, world coordinates, target list |
| [DEFA7.SRC](https://github.com/historicalsource/defender/blob/main/DEFA7.SRC) | RAND, RMAX, ASTST, PLRES, GEXEC, ISCAN, OSCAN | RandomSource, initial populations, groups, integrate |
| [DEFB6.SRC](https://github.com/historicalsource/defender/blob/main/DEFB6.SRC) | ASTRO, GETALT, GTARG, LANDST, LANDS0, LANDG, LANDF, SCZ0 | human_walk, altitude, target, spawn, lander, mutant |
| DEFB6.SRC | LKIL1, AFALL, AFALL2, P250, P500 | kill_enemy, fall_logic, catch, land |
| [BLK71.SRC](https://github.com/historicalsource/defender/blob/main/BLK71.SRC) | WVTAB | wave-one group count and velocity constants |

## A Lander is a process, not a waypoint path

The first wave starts with ten humans and a reserve of fifteen Landers. The executive releases five at a time, using the current Lander count and a timer. A Lander obtains a target through GTARG's rotating list; this is not a nearest-human search. It moves horizontally, maintaining altitude relative to the landscape until its high X byte matches the target's masked X byte. The approach switches to one-pixel horizontal steps and small vertical adjustments. When aligned, the Lander and captive share the same upward velocity. Near the top the captive is drawn inside and the Lander changes to a Mutant.

The original AFALL adds eight units of vertical Q8.8 velocity every four ticks, with a $0300 ceiling. The ground impact threshold is $00E0. A gentle landing awards 250; catching awards 500 and delivering the carried human awards another 500. Killing a Lander awards 150. The player can also accidentally shoot a human.

## Off-screen activity

ISCAN and OSCAN use unsigned subtraction on the circular 16-bit world. The active region extends from 100 pixels left of the camera to 400 pixels right of it. The scanner process runs its phases at offsets 0, 2, and 4 in an eight-tick cycle. Note the original ISCAN comment says eight times velocity, but the two shift pairs actually multiply by four. This implementation uses four on the inactive scan and one per tick for active actors. It retains the different integration cadence, without reproducing the exact list insertion or raster ordering.

## Validation boundary

Original source tables and sprite descriptors are used, but exact boot RNG consumption, appearance geometry, enemy projectile drawing, collision order, player death/restart, wave completion and all sound triggers remain to be verified or implemented. The rescue-test setup is deliberately artificial. It is not a second original wave or an attract mode. Headless tests validate the individual state transitions and exercise thousands of ticks; they do not prove MAME parity.

## Mutant pursuit (SCZ00/SCZ0, WVTAB/WDELT)

SCZ0 sleeps three ticks between decisions. It chooses horizontal direction using the original signed comparison of 16-bit positions, and selects one of two vertical behaviours using the unsigned window `(PLABX - OX16 + 380) & 65535 <= 0x700`. Inside this window it seeks the player's Y position; outside it avoids the player's firing line when their heights are close. SCZ10 adds or subtracts SZRY from the integer Y byte, wrapping values below YMIN to YMAX. The far branch enters SCZ10 even off screen. GEXEC applies WDELT every 40 wakes, 15 ticks apart. Wave-one SZXV starts at $0C and grows by $08 subject to a $60 ceiling (last reachable value $5C); SZYV starts at $0062 and its low byte grows by $08 subject to $FF (last reachable value $FA); SZSTIM starts at $2A and decreases by two to $08. SZRY stays one. The original byte-bound rejection is retained. Only Mutant parameters are advanced in this update; other WVTAB difficulty fields and exact scheduler timing remain future work.
