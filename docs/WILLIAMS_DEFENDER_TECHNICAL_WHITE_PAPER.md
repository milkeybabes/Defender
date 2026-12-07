# WILLIAMS DEFENDER
## Reconstructing an Arcade Original in Native Python

**A technical white paper on the 1981 Williams Defender software architecture, graphical techniques, enemy intelligence, difficulty, sound-board programming and preservation.**

*December 2026 · Educational reconstruction*

![Original-palette yellow-and-red Defender logo during Hall of Fame presentation](figures/title_preview.png)

> **Scope.** This paper describes the arcade source and the mechanisms implemented in this ROM-free Python translation. It distinguishes directly source-derived behaviour from host-platform approximations. It does not claim the program runs Williams ROMs or emulates every hardware bus cycle. The 6809 and 6808 assembly references are research material, not shipped ROMs.

## 1. Why Defender is a remarkable engineering exercise

Defender is not merely a side-scrolling shooter. It continuously manages a horizontally wrapped world, a camera that follows the spacecraft, a miniature scanner, ground inhabitants, enemies with specialized behaviour, overlapping visual effects, multiple sound requests and a rapid stream of player inputs. All this was built for tightly constrained early-1980s arcade hardware. The native project takes the original game's logic seriously: rather than repainting a lookalike, it translates recognisable mechanisms into readable Python while retaining the source's unusual choices.

The project has two goals that sometimes compete: **arcade fidelity**, meaning what a player sees and hears; and **educational legibility**, meaning a programmer can understand the data flow without emulating a whole CPU. Its practical architecture separates gameplay state, the graphics pipeline, the operator cabinet, source-derived sound synthesis and optional modern window presentation.

## 2. A map of the translation

| Original concern | Native implementation | Preservation approach |
| --- | --- | --- |
| Player movement and wrapped world position | `flight.py`, `inhabitants.py` | Fixed-point-style coordinates; scrolling camera relative to ship |
| Waves, parameters and timed reinforcements | `waves.py`, `difficulty.py` | WVTAB/WDELT-inspired byte-scale parameters and scheduling |
| Enemies and their behaviours | `inhabitants.py`, `inhabitants_art.py` | Lander, Baiter, Pod, Swarmer, Bomber and Mutant routines |
| Framebuffer and sprite composition | `render.py`, `effects.py`, `assets.py` | Raster/palette recreations including authentic-looking destructive effects |
| Attract mode and lettering | `attract_mode.py`, `title_intro.py`, `defender_logo_appear.py`, `williams_font.py` | Source-drawn Williams script and sequenced logo formation |
| Sound command generation and priorities | `defender_runtime_audio.py`, `williams_6808_core.py`, `williams_sound.py` | Native PCM synthesis and Williams-style event scheduling |
| Credits, two-player turns and settings | `cabinet.py`, `operator_settings.py`, `score_storage.py` | Separate player worlds and persistent operator state |
| Display, bezel and captures | `display_shell.py`, `avi_capture.py`, `screenshot_capture.py` | Presentation isolated from the logical game frame |

The code is deliberately organised into Python modules instead of an all-in-one monolithic translation. That makes isolated source checks, gameplay tests and auditory debugging possible without repeatedly rewriting the whole program.

## 3. The coordinate trick: a world larger than the screen

The spacecraft and enemies live in a larger wrapped horizontal domain, while the display shows only the local window around the player. Original-style values such as `PLAX16`, `PLABX` and `BGL` identify player position and scrolling origin. The renderer transforms world coordinates into screen coordinates, while the scanner provides a miniature contextual view of the wider battlefield.

The difference between a *position* and a *display coordinate* matters tremendously: when the ship thrusts, it may be the background that moves on screen. Objects must be placed relative to the same origin or they appear to wobble, jump, or reverse unexpectedly. In the translation, integer arithmetic and explicit masking preserve wraparound semantics rather than relying on unbounded Python coordinates.

![Corrected live Defender gameplay capture showing the final lives, smart bombs, scanner and terrain layout](figures/flight_preview.png)

The original packed graphics and background rules also limit what 'clean' modern rendering can do. An arcade-authentic visual bug can be the intended effect of direct writes into shared memory, not a mistake that should be automatically smoothed away.


### 3a. The ground: 256 bytes, 2,048 steps and two predecoded caches

The recognizable orange mountain horizon is neither a bitmap stored for each wave nor randomly generated scenery. The original `TDATA` terrain occupies **just 256 bytes**. Each of its **2,048 bits** is a one-pixel vertical step: one bit value raises the profile and the other lowers it. Beginning at altitude `$E0` (224), the decoder follows the bitstream around the entire planet. Exactly 1,024 of those bits are set and 1,024 clear, so the loop closes at the original height. The same profile wraps continuously as Defender scrolls.

`BGALT` decodes terrain heights into `ALTTBL`; the original includes two circular, predecoded drawing caches, **`TERTF0` and `TERTF1`**, so odd and even horizontal pixel alignments can be presented correctly. Each cache contains 152 records of three bytes and a duplicate sequence to permit reads across its circular boundary. This solves a specific graphics problem: the hardware framebuffer stores two horizontally adjacent pixels per byte, and shifting terrain by one pixel changes which nibble each pixel occupies. Scrolling therefore requires two alignments, not merely moving bytes sideways.

`BGOUT` advances the scrolling position `BGL`, erases previous terrain pixels using saved framebuffer addresses in `STBL`, and writes the next horizon from the selected cached records. An especially ingenious 6809 optimization temporarily points the hardware **S stack register** at the terrain records, using unrolled stack pulls and stores to draw rapidly. The 6809 is effectively using the stack as a fast sequential geometry reader. The native renderer recreates the decoded terrain and appropriate pixel alignment, **not** the original processor's stack-pointer trick or cycle-exact raster access.

The player's ship lives in a 16-bit circular world coordinate with five fractional bits: **32 world units per pixel**, a **2,048-pixel circumference** and ordinary 16-bit wraparound at the seam. The miniature scanner has its own coarsened terrain representation; it is not a resized screenshot. This is why the mountains, scanner and scrolling world remain spatially consistent even when the ship reverses direction.

![The complete original-source-derived 2,048-step planetary terrain profile](figures/planet.png)

The result is an elegant combination of **minimal terrain storage**, **bitwise height decoding**, **two prepared raster alignments** and **extremely fast direct writes**. It is one of Defender's finest examples of exploiting the exact capabilities of the 6809 and Williams framebuffer.

## 4. The Lander: target selection, kidnapping and interrupted states

Williams' `DEFB6.SRC` splits Lander behaviour among `LANDST`, `GTARG`, `LANDS0`, `LNDSAA`, `LANDSA`, `LANDG0`, `LANDG` and `LANDF`. A freshly spawned Lander gets a world position, vertical velocity, randomized horizontal velocity, shot timer and target-list cursor. `GTARG` walks an indexed humanoid list; it does not implement a sophisticated geometric nearest-neighbour search.

**Source state flow:**

`LANDST` (spawn) → `GTARG` (choose humanoid) → `LANDS0` (is that target still available?) → `LANDSA` (cruise, shoot, cycle picture) → `LANDG0` / `LANDG` (pickup alignment) → `LANDF` (carry captive upward). A failed target check returns through `LNDSAA` and may lead to another target or, once the humanoids are truly gone, to the game's Mutant/planet consequences.

Two subtle edge cases were exposed by unusually long late-wave playtesting:

**The last human is aboard the ship.** A humanoid carried by the player is alive, but not a walkable target. An earlier Python build prematurely returned from the Lander update when it could not find a walking humanoid, leaving some Landers apparently frozen in their picture cycle as they drifted downwards. The corrected translation lets the ordinary `LANDSA` animation and firing path continue whenever the source's target-list condition permits. This is a narrow fix, not an invented AI replacement.

**Two Landers pursue one human.** In the original `LANDG0`, the Lander stops its approach by clearing both velocity words:

```asm
LANDG0  CLRD
        INC    OTYP,X
        STD    OXV,X
        STD    OYV,X
```

When a pickup is interrupted, the retarget path can return to `LANDSA`, which adjusts *vertical* velocity but does not necessarily restore horizontal velocity. Consequently, an abandoned Lander can appear to inch sideways or hover above the landscape. The native implementation retains this distinction rather than assigning an artificial cruising speed. This is a particularly good example of why reverse engineering must respect the original state machine, including its inconvenient quirks.

## 5. Pods and Swarmers: deliberate attack passes, not homing missiles

The Pod release routine `MMSW` seeds each miniature Swarmer with randomized velocity, an acceleration byte, an activation delay and an independent shot timer. The original `MSWM` and `MSWLP` routines are economical and purposeful.

1. **Choose a horizontal attack direction** from the player-world-X comparison (`MSWM`).
2. **Steer vertically** using a signed acceleration value toward player Y (`MSWLP`), with clamping to ±`$0200`.
3. **Apply damping**, then add a small seed-derived random factor. This produces the familiar lively flutter.
4. **Overshoot before reversing.** A Swarmer may continue approximately 150 screen pixels beyond the player's world-X position before selecting a fresh attack direction.
5. **Fire independently.** `SWBMB` checks that the Swarmer is heading toward the player before producing its projectile and initializing another shot delay.

This is why a newly released group may initially seem unthreatening. The Swarmers do not pivot instantaneously toward the ship: they commit to fast horizontal passes while correcting their height. Later-wave horizontal velocity and attack opportunities increase with source-derived difficulty parameters. This information came from the actual `MMSW`, `MSWM`, `MSWLP`, `MSP` and `SWBMB` routines, not a generic pursuit algorithm.

![Original-source-driven Lander and other enemy presentation](figures/defender_enemy_catalogue.png)

## 6. The Baiter: difficulty escalates inside a wave

Perhaps Defender's cleverest pressure mechanism appears in `DEFA7.SRC`, `GEXEC` and labels `GEX00`–`GEX11`. The executive process runs every **15 logic ticks** and decrements `UFOTMR`. When the timer reaches zero it attempts a `UFOST` Baiter spawn, subject to an active-count limit of **12**. Importantly, `WVCHK` excludes Baiters from the mandatory enemies that determine wave completion. The game can keep harassing the player without letting those reinforcements prevent the wave from clearing.

The initial `UFOTIM` derives from the difficulty table and can be modified by later `WDELT` updates. But the timer's strongest acceleration is local to the wave:

| Required enemies remaining (excluding Baiters) | Timer behaviour |
| --- | --- |
| More than eight | Ordinary interval from `UFOTIM` |
| Four to eight | Timer may be clamped to `(UFOTIM >> 1) + 1` |
| One to three | Timer may be clamped to `(UFOTIM >> 2) + 1`; reload randomized by `RMAX` |

The comparison is not simply “wave 20 is faster than wave 2.” It is **the last few surviving enemies that provoke an unusually rapid succession of Baiters**. At the late-wave lower bound (`UFOTIM = $18`, i.e. 24 executive wakes), an uninterrupted ordinary interval is about 6 seconds at 60 Hz, while the near-empty-wave reload can be only a few executive wakes and hence feel close to one or two seconds. Exact observed gaps depend on countdown phase and random seed. More than one Baiter can stay alive at once.

```asm
GEX00   CMPA   #8          ; accelerate when few required enemies remain
        BHI    GEX002
        LDB    UFOTIM
        LSRB
        CMPA   #3
        BHI    GEX001
        LSRB
GEX001  INCB
        CMPB   UFOTMR
        BHS    GEX002
        STB    UFOTMR
```

The code is strikingly compact: the difficulty ramp uses two logical shifts, a comparison and a clamp. A player lingering with one or two enemies alive can face an escalating storm even without advancing the wave. The native implementation's `baiter_clock()` follows this structure, while `difficulty.py` reproduces the parameter deltas.

## 7. Wave-by-wave hardness: the original parameter tables

Williams did not use one global difficulty multiplier. `WVTAB` defines distinct starting populations and movement/attack parameters, while `GETWV` and `WDELT` update individual byte-sized values. The native `difficulty.py` holds the reconstructed table; the figures below are computed from that actual code, **not illustrative estimates**.

**Important configuration distinction:** these tables and the chart use **initial difficulty offset 0**, the conservative baseline used to validate the early waves. The archived Williams factory operator adjustment specifies an **initial difficulty offset of 5** and a difficulty ceiling of **15**. With that adjustment enabled, later-wave values can begin higher. The ceiling controls how many inter-wave parameter updates are applied; it is not a maximum playable wave number.

### Enemy populations and rescue rewards at wave entry

| Wave | Landers | Bombers | Pods | Rescue bonus / human |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 15 | 0 | 0 | 100 |
| 2 | 20 | 3 | 1 | 200 |
| 3 | 20 | 4 | 3 | 300 |
| 4 | 20 | 5 | 4 | 400 |
| 5 | 20 | 5 | 4 | 500 |
| 10 | 20 | 5 | 4 | 500 |
| 15 | 20 | 5 | 4 | 500 |
| 19 | 20 | 5 | 4 | 500 |
| 25 | 20 | 5 | 4 | 500 |

These are **wave-entry allocations**, not simultaneous on-screen counts: Landers may be released in squads; Pods can release many Swarmers, and Mutants also arise from gameplay events. The number of humans alive depends on what the player preserved. `100 × min(wave, 5)` is the award **per survivor**, so it reaches 500 from wave 5 onwards.

### Horizontal speed and attack pressure

| Wave | Lander X | Mutant X | Swarmer X | Lander shot timer | Baiter interval |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 22 | 12 | 22 | 74 | 212 |
| 2 | 30 | 28 | 30 | 58 | 196 |
| 3 | 38 | 36 | 32 | 42 | 164 |
| 4 | 46 | 40 | 34 | 42 | 148 |
| 5 | 48 | 44 | 36 | 40 | 144 |
| 10 | 58 | 64 | 46 | 30 | 124 |
| 15 | 68 | 84 | 56 | 20 | 104 |
| 19 | 76 | 96 | 64 | 16 | 88 |
| 25 | 76 | 96 | 64 | 16 | 88 |

![Wave-by-wave original-source-derived horizontal velocity parameters](figures/wave_velocity_progression.png)

**How to read this:** horizontal velocity values are stored in original fixed-point units (1/32 pixel per logic tick), rather than being percentages or modern pixel/second speeds. Lower shot-timer parameters generally mean more frequent opportunities to fire; the Baiter interval is counted in **15-tick executive wakes**, not single frames. Actual threats also depend on movement scheduling, random values, existing enemies and the within-wave acceleration.

### The difficulty clock: approximately every ten seconds

Within each wave, `GEXEC` counts **40 executive wakes**, with each wake spaced by **15 logic ticks**: 40 × 15 = **600 ticks**, or roughly ten seconds at 60 Hz. `WDELT` then attempts per-parameter adjustments such as **+3** Lander horizontal velocity, **+8** Mutant horizontal velocity and **+8** Swarmer horizontal velocity, while shortening the Lander shot timer by **4** and Baiter interval by **12**. An adjustment is **rejected** if it crosses that parameter's source-defined limit; it is not clamped to the limit.

This explains why **the same wave can become harder if you take too long**, even before the special end-of-wave Baiter acceleration. Later waves also apply *inter-wave* updates (for example, Lander X +2, Mutant X +4, Swarmer X +2, Baiter interval −4) to the repeated wave-four parameter base. These two independent layers of escalation are a major part of Defender's feel.

For the complete parameter-by-parameter data—including high/low velocity bytes, Mutant shot settings and original value bounds—see `docs/research/progression_and_clocking.md` and the runtime `difficulty.py`.

## 8. Wave construction and the restoration of humanity

The game's wave bookkeeping is not merely a counter of visible sprites. It combines active Landers, reserve Landers, Bombers, Pods, Swarmers and Mutants. The world can start new Lander squads from a reserve, and later waves alter speed and shot-delay parameters. The translation models this in `waves.py` and `difficulty.py`.

Humanoid survival is persistent across waves, and the original operator setting can restore the humanoid population periodically (the translation's factory setting uses every fifth wave). A completed wave awards survivor bonuses using the count still alive at the moment of completion. One particularly delicate ordering case arises if the final enemy dies at the same instant as the player's last ship: the bonus must be processed before the final game-over decision, since the award can even cross an extra-life threshold. The code retains that order rather than shortcutting it to “ship dead, end game.”

## 9. When explosions write through the landscape

A modern renderer would usually composit sprites onto a clean surface, carefully clipping damage to the intended effect. The original Williams player explosion instead updates a shared packed framebuffer. The `PLEX` particle routine clears the *previous* particle position by writing into display memory; if that address overlaps terrain, it erases real landscape pixels. This temporary damage is an arcade artifact, not arbitrary corruption.

The Python renderer rebuilds the logical frame each time, so it must **remember the erased addresses** and reapply those erasures after reconstructing terrain but before drawing the current particles. `effects.py` and `render.py` preserve that order. The original two-tick white flash after the player explosion is also represented separately. After respawn, the clean terrain reappears.

![Source-derived laser and impact motion analysis](figures/laser_trajectory_analysis.png)

This is a useful philosophical lesson: visual fidelity can require simulating side effects of old memory organisation even when the host graphics API would make it easy to hide them.

## 10. The Williams 6808 sound board: why one mixer setting mattered

Defender has more than a collection of isolated samples. The gameplay code issues prioritized commands; a separate Williams sound system runs sequences and synthesizes waveforms with its own timing semantics. The translation separates event routing (`defender_runtime_audio.py`), source-sequence data (`defender_sound_sequences.py`), low-level generation (`williams_6808_core.py` and associated Williams sound modules) and Pygame playback.

A particularly elusive error survived substantial waveform work: the **Pygame mixer format did not match the sample data's intended format**. The correct native configuration is explicitly locked to 48,000 samples/second, signed 16-bit samples, one channel, and a 256-sample buffer:

```python
pygame.mixer.pre_init(48000, -16, 1, 256, allowedchanges=0)
```

The runtime also verifies `pygame.mixer.get_init()` before accepting the generated buffers. An unsigned-versus-signed or differently scaled mixer interpretation can make perfectly generated PCM sound radically wrong. Fixing the playback contract, rather than rewriting the music or effects, was the decisive step in making the sound convincing by ear. The short executive command scheduler and the complete finite DAC buffer duration must also remain distinct: cutting a sound at the next 16-ms command boundary can incorrectly truncate a natural waveform tail.

Not every isolated effect was demonstrated to be sample-identical to MAME on every platform. The stronger claim is that the audio is **source-derived and was compared extensively**, with the verified mixer contract retained from the successful build.

## 11. Attract mode: a tiny animated advertisement

The attract sequence is a program in its own right. It includes the original-style initial diagnostics, the handwritten Williams logo, the animated construction of the DEFENDER wordmark, Hall of Fame, instructional tableau, scanner action, explosions and enemy catalogue. Recreating the title meant following the source's formation sequence rather than simply placing a static logo image on screen. Fifteen separate components are assembled over multiple frames; text and illustration colours follow their own cycling processes.

![Hall of Fame](figures/hall_preview.png)

The original font and screen composition matter because players remember the *rhythm* of these screens. The project measured attract snapshots and timing against an arcade/MAME reference while retaining Python-drawn graphics. The cabinet also keeps separate worlds for alternating two-player sessions and provides operator settings and score persistence, making the experience a cabinet recreation rather than a single endless gameplay loop.

## 12. Presentation and video capture are deliberately separate

The logical frame is **292 × 240**, independent of the Windows window size. `display_shell.py` stretches or positions the completed frame for the user's chosen display mode. **F10** toggles the Divemaster artwork; **F11** toggles fullscreen. Because these are independent, the application supports four modes: windowed/plain, windowed/bezel, fullscreen/plain and fullscreen/bezel. Bezel off is the startup default.

The overlay is strictly decorative. It cannot influence collision, sound, progression or the raw screenshot/AVI image. The Windows application uses an original-data-based Defender ship icon and “Williams Defender” caption. This clean separation is a good preservation design: the modern convenience feature cannot accidentally change an arcade timing calculation.

## 13. Validation: tests, source comparisons and honest limitations

At the final regression checkpoint, **356 automated tests** passed. During its development, the player also performed extended later-wave sessions reaching more than 400,000 points, exposing rare Lander edge cases that were then checked against source. Testing combined focused state tests, source-aided logic audits, pixel/frame comparisons and repeated listening checks.

However, **tests passing does not certify complete MAME parity**. The research notes identify places where timing, effect-allocation overflow or low-level video/audio side effects are approximated. The executable is a native reimplementation, not a transistor-, chip- or instruction-cycle-accurate hardware simulator. Its strength lies in a reproducible, readable translation that keeps the original's identifiable algorithms, oddities and audiovisual feel.

## 14. Lessons for programmers

**Small state machines can beat clever generic AI.** Landers and Swarmers behave convincingly through a few persistent velocity words, timed callbacks and narrowly chosen state transitions.

**Time pressure can be designed with counters, not spectacle.** The Baiter timer proves that a cheap bit-shift and clamp can reshape the player's experience across a wave.

**Hardware bugs are part of game history.** Palette cycling, destructive erasures and stranded zero velocities were observable features of the original implementation, whether or not the original authors planned every outcome.

**Audio is a complete chain.** Source-faithful wave synthesis is insufficient if the mixer interprets the bytes in a different format.

**Presentation must remain optional.** An attractive cabinet overlay should be a layer on top of the simulation rather than a fork of it.

## Source bibliography and code-reading guide

- Original Williams Defender disassembly: https://github.com/bpeatman/defender-1
- Key routines in `src/defb6.src`: `GTARG`, `LANDST`, `LANDS0`, `LNDSAA`, `LANDSA`, `LANDG0`, `MMSW`, `MSWM`, `MSWLP`, `SWBMB`, `UFOST`, `UFONV`.
- Executive and wave logic in `src/defa7.src`: `GEXEC`, `GEX00`–`GEX11`, `WVCHK`, player-death and score/bonus dispatch.
- Table and raster references in `src/blk71.src`: `WVTAB`, original graphics and effect tables.
- Williams sound ROM source: https://github.com/historicalsource/williams-soundroms (including `VSNDRM1.SRC`).
- Included research appendices: `docs/research/`; included program modules are the closest readable Python equivalents.

*Original Williams graphics, title, trademarks and historical game data remain subject to their respective rights. This paper is independent educational documentation of a source-derived reconstruction.*
