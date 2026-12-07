# Defender V16 — Native 6808 sound laboratory and full command audit

This is a development checkpoint, **not a declaration that all sounds match MAME**.
The game's three approved V07 effects are unchanged, as are the six native
GWAVE outputs previously measured against MAME and the default gameplay
sound code. The original Williams sound command set has **31 codes**, but
not all codes are independent audio effects: `$13` terminates background
sound; `$1B` selects organ tune mode, and `$1C` requires subsequent note
parameters. A single isolated WAV is not a meaningful test for those.

## What V16 adds

- Source-based F2 preview coverage for all 31 commands (`$01`–`$1F`).
  Native routines are used throughout; **no MAME WAV playback**.
- A translation of the actual 6809 `SNDLD`/`SNDSEQ` priority and repetition
  tables into `defender_sound_sequences.py`, including 26 named events.
- Direct waveform, onset, and spectrum comparison against the existing MAME
  captures (see `docs/audio_parity/command_inventory.csv`).
- A complete offline evaluation script: `tools/analyze_all_commands.py`.
  This uses numpy/scipy/matplotlib for development **only**.
- Separate labels in F2 for measured, user-approved, unverified and stateful
  commands, avoiding misleading indications of parity.

## Current evidence

| Status | Commands | Confidence |
|---|---|---|
| Approved V07 | `$14` laser, `$15` appear, `$16` thrust | User listened and approved; generator preserved exactly |
| GWAVE measured | `$01`, `$05`, `$06`, `$08`, `$0C`, `$0D` | 96–99% short-window correlation with MAME in the original comparison |
| Source-based native candidates | 15 further commands | Implemented in F2, **not yet certified** |
| Stateful audio previews | `$0E`, `$0F`, `$10`, `$12` | Behavior depends on earlier command state; an F2 clip is only one window |
| Control/parameter commands | `$13`, `$1B`, `$1C` | Not standalone sampled effects |

The raw MAME recordings contain approximately 80 ms of identical audio before
the requested command and were obtained without stopping Defender's attract
sound dispatcher. Some long captures therefore contain *other* sounds. Exact
waveform parity outside their relatively clean onsets cannot be inferred from
the existing recordings. See the individual scores in the CSV rather than
using one number as a blanket statement of sound accuracy.

The present `$0A` native command is still the low GWAVE sound the tester
reported. The *power-on startup sound* is a **separate event**, explicitly
described in the original Williams July 1981 setup booklet as sounding
during the ROM/RAM/battery checks, before the normal game-over screen.
The main program then has a distinct `$0A` one-player start command.
Therefore tuning `$0A` to resemble the power-on jingle was a category error.
The approved V07 appearance cue remains triggered at the beginning of
gameplay, exactly as in V15, and is not mislabeled as the power-on sound.

Original setup booklet (July 1981):
https://manualzz.com/doc/3589590/williams-electronics-defender-arcade-game-manuel-d-utilis...

For the later attract-mode work, Defender also uses a two-stage organ
command followed by parameters for *Phantom* and *Toccata* high-score tunes
(`amode1.src` and `VSNDRM1.SRC`). These are not single `$1B`/`$1C` sounds.
The 26 game-event sequences in this build do not yet translate the attract
high-score routine; that remains part of the subsequent attract-mode pass.

## F2 commands

Use F2, Up/Down to select, Enter to play, Tab to switch synthesis versions,
G to gate the original game-command window or hear the complete buffer,
Space to stop, and F2/Esc to return to gameplay. The default diagnostic
mode is now **Defender 6808** (full available command bank); V07, Robotron,
V12 and measured modes remain available for comparisons.

**The default game is unchanged.** The `--audio-timing` option retains V15's
four measured enemy effects and original V07 synthesis. The new source
command catalog and provisional candidates have deliberately *not* been wired
to gameplay, avoiding inaccurate Mutant and startup sounds.

## Actual source references

- Sound ROM: Williams `VSNDRM1.SRC` (Defender, Sam Dicker, October 1980).
- Main-game sound scheduler: Defender `DEFA7.SRC` and `DEFB6.SRC`.
- Shared core cross-check: Robotron `VSNDRM3.SRC`. `GWLD`/`GWAVE` are
  instruction-for-instruction identical, and the first 13 vectors match.
- Reference hardware: MAME Defender, 6808, PIA and MC1408 DAC.

## Remaining source-driven audio faults

The visual audit confirms that `$09` Mutant fire, `$0A` one-player start and
several other commands diverge beyond the opening portion; some may be
interrupted by the attract-mode program in the MAME recordings. The source
programs for cannon, scream, radio, organ and variable-duty sounds need more
precise cycle timing before they can be called complete. The 6809 sound
sequencer is now translated, but should only replace live gameplay scheduling
once the remaining DAC commands are accurately established.
