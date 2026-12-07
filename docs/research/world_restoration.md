# Death and world reconstruction

## Original source

`DEFA7.SRC` — `PLEND`, `PDEATH`, `PLSAV`, `PLRES`, `PLSTR0`, `PLS01`, `RSW0`, `RSCZX`, `TIER`, `GEXEC`, `PLE01`, `BONUS`. `DEFB6.SRC` — `SCZST`, `PRBST`, `TIEST`, `MMSW`. Sources: https://github.com/historicalsource/defender.

`PLEND` calls `PLSAV` before the death sequence. `PLSAV` saves `ASTCNT` and the enemy state table, merging the active enemy counts with the remaining reserves. The record does not preserve individual actor coordinates. `PLRES` clears the active counts and reconstructs the population from the saved state. The executive initializes its Baiter timer, squad timer and difficulty-update counter afresh.

| State | Save/restore behavior in V05 |
|---|---|
| Humanoids | Count all surviving humans, including abducted, carried or falling. Redistribute on ground via ASTST-style initialization. |
| Landers | Active and unspawned totals combined into the reserve, released in normal squads. |
| Mutants | Recreated through SCZST-style placement outside the 600-pixel protected region. |
| Pods | Recreated as surviving Pods, without scoring or splitting. |
| Bombers | Recreated in squads of up to three. |
| Swarmers | Recreated in clusters of up to six via the same MMSW initializer used for Pod splits, with exact saved counts. |
| Baiters | Discarded; the original Baiter interval restarts. |
| Projectiles and effects | Discarded. |
| Difficulty | Preserve current per-enemy parameters including intra-wave deltas. Restart the 40-wake counter. |
| Score, replay threshold, lives and bombs | Preserved, apart from consuming the lost ship. |
| Planet | Derived from surviving human count; no new-wave restoration on death. |

## Death on the final kill

`PDEATH` calls `WVCHK` after the particle sequence. If no required enemy remains, `BONUS` executes before the check for remaining ships. This means a bonus can earn a replay even after the player's final ship was lost. V05 handles this as a separate bonus-after-death transition.

## Native translation details

`restoration.WorldSave` is an immutable population and difficulty record. It deliberately contains no reference to an existing Actor object. The live world is cleared at the end of the approved death animation. The ordinary respawn path then waits $60 (96) logical ticks, corresponding to `PLS01`, before reconstructing the live objects. Isolated effect tests omit the inter-ship wait. Exact ROM boot RNG consumption, the low byte carried through the RSW0 RAND caller, per-process scheduling, and raster/IRQ behavior during death and restart remain approximate. The current renderer uses a frozen scene during death and a cleared playfield during the wait; these need comparison to a live original capture. No original hardware processor exhaustion is simulated.

## Test fixture

`runme.bat --respawn-test --invincible` starts a deliberately artificial wave-three situation and forces a death. The saved state contains nine humans, eight Landers (active plus reserve), four Bombers, two Pods, one Mutant and five Swarmers. One Baiter is discarded. The three intra-wave difficulty increments survive. F3 repeats the test.
