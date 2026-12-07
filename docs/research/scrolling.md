# The 256-byte planet: how Defender scrolls

The remarkable part of Defender is not simply that it scrolls: it does so on a packed-pixel framebuffer, while independently simulating a cylindrical world. The original implementation can be studied in [BLK71.SRC](https://github.com/historicalsource/defender/blob/main/BLK71.SRC), [DEFA7.SRC](https://github.com/historicalsource/defender/blob/main/DEFA7.SRC), [DEFB6.SRC](https://github.com/historicalsource/defender/blob/main/DEFB6.SRC), [AMODE1.SRC](https://github.com/historicalsource/defender/blob/main/AMODE1.SRC) and [PHR6.SRC](https://github.com/historicalsource/defender/blob/main/PHR6.SRC). The following diagrams and numerical descriptions are source-derived; they are not a cycle-exact measurement of Red Label MAME.

![Actual native flight renderer](flight_preview.png)

## 1. A map without tiles

`TDATA` comprises 256 bytes. Read the bits from most to least significant; start at altitude `$E0` (224). A set bit moves up one pixel, a clear bit moves down one. The 2,048 bits contain exactly 1,024 ones and 1,024 zeroes, so the profile returns to the original height. The first byte `$2A` (`00101010`) yields altitudes 224, 225, 226, 225, 226, 225, 226, 225, 226. The original decoder can advance or retreat in the stream using paired bit counters and rotation routines. There is no randomly generated mountain profile on each wave.

`BGALT` decodes alternate vertices into `ALTTBL`, a 1,024-byte height lookup for gameplay. Its dimensions are `TLEN*4`, with `TLEN=$100`. The flight build decodes all vertices into a 2,048-entry tuple, then samples alternate entries into the equivalent table. It keeps the source's true map, not a line artist's approximation.

![Complete source-derived planetary terrain](planet.png)

## 2. Why two terrain caches?

The display stores two horizontal pixels in each byte. Its address high byte selects a packed column; the low byte selects the raster row. Incrementing the high byte by one moves two pixels horizontally, not one. A diagonal step pair can therefore be represented using three bytes: a Y offset followed by the two bytes written in successive raster rows. For example, `$70,$07` draws the left pixel above the right; `$07,$70` draws the opposite arrangement. Colour index 7 identifies terrain.

`TERTF0` and `TERTF1` are two circular caches, one for each possible pixel alignment. Each contains 152 three-byte records (`$1C8` bytes) plus a duplicate of those records, so a contiguous read can cross the circular boundary without testing each item for wrap. These caches are $390 bytes each. `ADDL01` and `ADDR01` maintain the entering edge when the camera changes its integer pixel position; the other edge's bit-stream state is also advanced or rewound. `BGL` low-byte bit 5 picks the alignment. Two neighbouring X pixels have their own nibble, so Defender can scroll by one pixel, not just by one byte.

The flight build implements two deque caches with the same 152 pairs and alignment selection; the original performs more intricate bit-level maintenance, not Python tuple lookups. Both produce the expected profile from `TDATA`. Tests traverse the circular seam in both directions.

## 3. Fast writing, not moving an entire bitmap

`BGOUT` quantizes `BGL` to `$20` boundaries, updates the edge tables and selects the appropriate cache. Then it saves the CPU's hardware stack pointer, temporarily points S at the terrain table and uses a repeated unrolled sequence of stack pulls and stores. A three-byte record is fetched as B and U, used to compute the next screen address, then written with a single 16-bit store. The old terrain address from `STBL` is first erased, and the new address is retained for next time. The loop writes eight records before checking its loop counter. `STBL` holds 152 two-byte addresses. Finally it restores S.

This is a clever software drawing pipeline, not a horizontal hardware scrolling register, nor a bulk framebuffer shift. The source's bank switch selects block 7 for terrain processing. At the interrupt boundary the terrain routine runs, while the sprite and player rendering is organized around raster positions. Stars, objects, and the scanner have separate update paths. Native Python redraws a small framebuffer from the cached geometry; it does not reproduce the stack trick or actual raster contention.

## 4. The planet is a number

`BGL` holds the left edge in a 16-bit circular coordinate with 5 fractional bits. Thus one physical pixel equals 32 units and 65536 units equal the entire 2048-pixel circumference. A normal 16-bit addition handles crossing the seam. `PLAX16` is instead an 8.8 screen-space packed-column coordinate: $0100 corresponds to two pixels. The world-space ship position is computed from `BGL + ((PLAX16 >> 2) & $FFE0)`, which converts the packed screen coordinate to world units and drops the remaining fractional pixel bits. The ship's facing direction and velocity are separate, which is why reversing does not instantly reverse its trajectory.

## 5. The distinctive feel

`PLAYER` maintains a 24-bit `PLAXV`. If `v` is the signed high 16-bit word, the damping step subtracts `4*v` from the full 24-bit value. Holding thrust adds +$0300 or -$0300 according to facing. The upper word subsequently clamps to ±$0100. In the ordinary uninterrupted native test, acceleration approaches 192 units/tick, six pixels per tick; this is an equilibrium due to damping, not the hard clamp (eight pixels/tick). Releasing thrust reduces velocity gradually. `PLAX16` tends towards base $2000 while facing right or $7000 while facing left, with a velocity-dependent offset. It moves towards the desired position at no more than one packed column per update, compensating large adjustments with `BGDELT` ($0040 or -$0040). The background is advanced by velocity minus this compensation. This keeps a moving ship away from the leading edge and preserves more room to see threats in front.

Vertical motion begins at one pixel per tick, increases by $0008 (1/32 pixel per tick) toward a two-pixel cap, and stops immediately when the stick is released. The original `REV` debounces the button; the native build commits facing after updating flight, approximating the source display/scheduler relationship.

![Native flight trace](flight_trace.png)

## 6. A second view of the world

The scanner uses its own miniature terrain table, `MTERR`. Its left edge is `BGL - ($8000 - 150*32)`, with a 64-entry phase derived from the high six bits. The complete miniature profile occupies 64 packed columns (128 pixels); each pixel represents 16 world pixels. This is not merely a scaled screenshot. The arcade also plots active and inactive object lists on the scanner, regardless of whether those enemies are in the main viewport. The original `SCPROC`, `OSCAN` and `ISCAN` transfer objects between active and inactive lists and advance inactive positions in coarser batches. These objects will be added later; this version only draws the terrain and ship marker. The scanner currently updates every native tick rather than the original staggered schedule.

## 7. How to validate the translation

The native source units can be exported to CSV with `--trace`. Start at a stationary ship; accelerate fully in one direction, release thrust, reverse while still drifting, then cross the planet seam. Compare visible position, terrain phase, radar and camera movement with MAME. A screenshot verifies appearance, not temporal parity. Current tests validate arithmetic invariants and cached terrain against direct decoding, not arcade cycle equivalence. The source's geometry and ship physics provide the basis for subsequent refinement.
