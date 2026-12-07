# Wave progression and clocking

Source: [BLK71.SRC](https://github.com/historicalsource/defender/blob/master/BLK71.SRC) `WVTAB`; `DEFA7.SRC` `GETWV`, `WDELT`, `GEXEC`, `BONUS`, `SCORE`, `RCHK`, `SCRTRN`; `PHR6.SRC` player records; `ROMC8.SRC` factory adjustments; `AMODE1.SRC` `CPXCY` high-score comparison.

## Wave parameters at entry

The table below uses initial difficulty offset 0 to preserve the approved first two waves. The archived source factory defaults are 5 initial, 15 ceiling, restoration every 5 waves. Use `--difficulty 5` to select the archived factory offset. For waves beyond four, GETWV repeats the wave-four column and applies `min(ceiling, max(0,wave-4)+initial)` inter-wave updates. WDELT rejects an out-of-range candidate rather than clamping it. Vertical velocity high/low bytes update independently. GEXEC applies intra-wave deltas every forty 15-tick wakes (~10 seconds), including on wave one. The Baiter interval intra-wave delta is -12 ($F4), not -4 (which is the inter-wave delta).

| Wave | Landers | Bombers | Pods | Lander X | Lander Y | Lander fire timer | Mutant X | Swarmer X | Baiter interval | Bonus/human |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 15 | 0 | 0 | 22 | 112 | 74 | 12 | 22 | 212 | 100 |
| 2 | 20 | 3 | 1 | 30 | 176 | 58 | 28 | 30 | 196 | 200 |
| 3 | 20 | 4 | 3 | 38 | 256 | 42 | 36 | 32 | 164 | 300 |
| 4 | 20 | 5 | 4 | 46 | 256 | 42 | 40 | 34 | 148 | 400 |
| 5 | 20 | 5 | 4 | 48 | 256 | 40 | 44 | 36 | 144 | 500 |
| 10 | 20 | 5 | 4 | 58 | 256 | 30 | 64 | 46 | 124 | 500 |
| 14 | 20 | 5 | 4 | 66 | 256 | 22 | 80 | 54 | 108 | 500 |
| 19 | 20 | 5 | 4 | 76 | 256 | 16 | 96 | 64 | 88 | 500 |
| 25 | 20 | 5 | 4 | 76 | 256 | 16 | 96 | 64 | 88 | 500 |

X velocity units are 1/32 pixel per tick; Y units are 1/256 pixel per tick. Timer fields are raw source parameters, not exact shot periods. Baiter timer uses 15-tick executive wakes and is shortened further near wave completion. Bombers have a fixed speed cap, and Pods split into Swarmers with separate movement. The population is not a single aggression scalar.

Wave completion pays `100 * min(wave,5)` per surviving human. On entering waves 5,10,15,... the original restoration setting replenishes ten humans and restores terrain. The WCTAB border palette cycles every eight waves. Native wave numbering continues past 255 rather than reproducing the unverified original one-byte wave-counter overflow.

## The million-point replay bug

The original player record contains four BCD score bytes, but SCRTRN displays only the low six digits. RCHK compares the low six score digits against the three-byte next-replay level. SCORE adds the 10,000-point replay interval to the high two bytes of that level with DAA, discarding final carry. Only one replay award is checked per scoring event. Thus at 990,000 the next-replay level becomes zero. Every subsequent qualifying score event before the visible score rolls over awards one ship and bomb, moving the threshold 10,000 each time (modulo 1,000,000). After rollover, awards wait until the new visible score meets the advanced threshold; 100 further awards wrap the threshold again. The native code preserves this rather than using an unbounded `while score >= next_bonus` loop.

| Event | Internal score | Visible score | Next replay |
|---|---:|---:|---:|
| Before threshold | 989,975 | 989,975 | 990,000 |
| Shoot a mine | 990,000 | 990,000 | 0 |
| Shoot another mine | 990,025 | 990,025 | 10,000 |
| Shoot another mine | 990,050 | 990,050 | 20,000 |

The greatest normally attainable displayed value is 999,975 because ordinary scoring awards are multiples of 25. This is corroborated by Doug Mahugh's 1982 Defender guide, [Chapter 11](https://www.dougmahugh.com/defender-chapter11/). High-score entry is still pending, but CPXCY also compares only the low six score digits. The extra-ship sound is pending. `runme.bat --clock-test` seeds a near-threshold score of 989,900 and next replay 990,000 for live testing. The score seed is a test convenience, not an arcade start condition.

## Verification

120 automated tests pass, including later-wave population/parameter checks, restoration, capped bonus, score rollover, 100 replay awards, one replay per scoring event, and 20,000 headless ticks across waves 3, 4, 5, 14 and 25. Prior wave-two test updated to expect advancement into wave three; one Baiter test updated for the corrected intra-wave decrement. Exact scheduler timing, MAME comparison, sound, high-score persistence and player-death population reconstruction remain pending.
