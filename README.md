# Williams Defender (1981) — Native Python Edition

**A source-derived, ROM-free recreation of Williams Electronics’ Defender, written in Python and pygame-ce.**

This is a native translation of the arcade game's systems, **not a Motorola 6809 emulator**. It does not load original game ROMs, MAME, or recorded audio during play. The game recreates the original attract sequence, horizontally scrolling world, enemies, humanoid rescue, progression, scores, and the Williams sound system. Original game and sound-board assembly informed the implementation.

![Defender title sequence](docs/figures/title_preview.png)

## Quick start (Windows)

Install **Python 3** and `pygame-ce` once:

```bat
python -m pip install -r requirements.txt
```

Double-click **`runme.bat`**. Alternatively run `python game.py`. `runme.bat` accepts options, for example `runme.bat --invincible --wave 12`.

Normal startup opens the original-style Williams attract sequence; insert a coin to begin. No arcade ROM files or ffmpeg installation is required for gameplay or native AVI output.

## Controls

| Key | Function |
| --- | --- |
| `5` | Insert coin |
| `1` / `2` | Start one / two players (requires credits unless free play is enabled) |
| `A` / `Z` | Up / down |
| `Left Alt` | Reverse |
| `Enter` | Fire |
| `Right Shift` | Thrust |
| `Right Ctrl` | Smart bomb |
| `Space` | Hyperspace |
| `F1` | Operator/settings menu from attract mode |
| `F2` | Sound laboratory |
| `F3` | Reset to attract |
| `F5` | Pause |
| `F6` | Mute |
| `F10` | Toggle optional Divemaster cabinet bezel (off by default) |
| `F11` | Fullscreen/windowed toggle |
| `F12` | Save next numbered PNG screenshot |
| `Esc` | Quit |

Gameplay keys can be changed in **`controls.json`**. F10 and F11 are independent: windowed/fullscreen × bezel on/off. The bezel does not appear in captures.

## Useful options

```bat
runme.bat --invincible --wave 12
runme.bat --fullscreen
runme.bat --no-sound
runme.bat --avi defender.avi --avi-frames 3600
runme.bat --avi attract.avi --record-attract --avi-frames 3600
runme.bat --help
```

`--wave N` accepts waves 1–255. `--invincible` is for inspection/testing and bypasses player deaths. The application contains additional documented test and trace flags, accessible with `--help`.

## What makes this edition different

- **Source-based enemy behaviour:** Lander abduction and retargeting, Swarmer attack passes, Baiter pressure, Bomber mines, Mutant chasing, Pods and humanoids.
- **Original-looking graphics:** Williams handwritten opening, 15-piece Defender logo construction, original bitmap fonts, palette cycling, scanner, stars and packed raster graphics.
- **Original-style audio:** Native 6808-derived sound generators and command prioritization with a deliberately fixed 48 kHz, signed 16-bit, mono mixer. No runtime WAV assets or captured MAME samples.
- **Arcade mechanics:** Wave bonuses, periodic humanoid restoration, smart bombs, hyperspace, two-player alternating turns, score and initials entry, persistent Hall of Fame, cabinet operator settings.
- **Pure presentation layer:** Optional bezel in four display combinations; 292×240 logical output and original gameplay frame remain independent from presentation.

## Files and persistence

The root directory contains only runnable Python modules, the Windows launcher, dependencies, data tables and controls. `bezel/` has the optional cabinet art and ship icon. The detailed **[technical white paper](docs/WILLIAMS_DEFENDER_TECHNICAL_WHITE_PAPER.md)** and figures are under `docs/`; a printable **PDF version** is included alongside it. Supporting research notes are archived in `docs/research/`.

High scores and operator settings are saved to **`defender_settings.json`** at runtime. This is a user-generated file, not bundled into the release. Keep a backup if you want to preserve your cabinet history when upgrading. F12 screenshots are created under `screenshots/`.

## Verification and scope

The release is based on the final tested game build. During development, 356 automated unit/regression tests passed, with extensive frame and sound reviews against MAME references and the original assembly. Some hardware-level effects remain approximate; the project does **not** claim cycle-perfect emulation or universal sample-perfect audio. No game logic or audio code was altered for the GitHub cleanup.

## Credits and historical references

The original arcade game and trademarks belong to their respective rights holders. This is a noncommercial educational reconstruction, not affiliated with Williams. Original game source studied: [bpeatman/defender-1](https://github.com/bpeatman/defender-1). Original Williams sound-board source: [historicalsource/williams-soundroms](https://github.com/historicalsource/williams-soundroms). Bezel artwork: supplied Divemaster artwork; retain the creator's credit when redistributing.

**Rights note:** This repository contains a source-derived reimplementation and game-specific art/data reconstructed from Williams material. ROM-free does not mean that every underlying visual, sound, name, or derived asset is free of intellectual-property restrictions. Rights-holder requests should be reviewed and respected.
