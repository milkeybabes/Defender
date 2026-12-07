"""Collision-safe numbered F12 screenshots for Defender.

Numbering is persistent across launches because it is determined from files on
 disk rather than reset to 1 when the program starts. Screenshots are saved
from the program's native 292x240 RGB frame, not scaled desktop content.
"""
from pathlib import Path


def next_screenshot_path(folder=None, prefix='defender'):
    folder = Path(folder) if folder is not None else Path(__file__).resolve().parent / 'screenshots'
    folder.mkdir(parents=True, exist_ok=True)
    last = 0
    for entry in folder.glob(f'{prefix}_*.png'):
        suffix = entry.stem[len(prefix) + 1:]
        if suffix.isdecimal():
            last = max(last, int(suffix))
    number = last + 1
    path = folder / f'{prefix}_{number:04d}.png'
    while path.exists():
        number += 1
        path = folder / f'{prefix}_{number:04d}.png'
    return path
