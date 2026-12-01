"""Two-ground matting: a clear-ground RGBA picture laid on black and on white, and back.

A model that sees only RGB (an upscaler, a frame interpolator) is run on both layings; since the girl is the same in
both, it treats her the same, and the pair gives back her alpha and colour:
  on black B = a * c,  on white W = a * c + (1 - a) * 255  =>  a = 1 - (W - B) / 255,  c = B / a

usage: python -I matte.py split <in dir> <black dir> <white dir>
       python -I matte.py join <black dir> <white dir> <out dir>
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def split(src: Path, black: Path, white: Path) -> None:
    black.mkdir(parents=True, exist_ok=True)
    white.mkdir(parents=True, exist_ok=True)
    for path in sorted(src.glob("*.png")):
        rgba = np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)
        alpha = rgba[..., 3:4] / 255
        on_black = rgba[..., :3] * alpha
        on_white = on_black + (1 - alpha) * 255
        Image.fromarray(np.rint(on_black).astype(np.uint8)).save(black / path.name)
        Image.fromarray(np.rint(on_white).astype(np.uint8)).save(white / path.name)


def join(black: Path, white: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for path in sorted(black.glob("*.png")):
        on_black = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
        on_white = np.asarray(Image.open(white / path.name).convert("RGB")).astype(np.float32)
        # The three channels each tell alpha; their mean is steadier than any one.
        alpha = np.clip(1 - (on_white - on_black).mean(axis=2, keepdims=True) / 255, 0, 1)
        colour = np.where(alpha > 1 / 255, on_black / np.maximum(alpha, 1e-6), 0)
        rgba = np.concatenate([np.clip(colour, 0, 255), alpha * 255], axis=2)
        rgba = np.rint(rgba).astype(np.uint8)
        # Faint haze the models leave on the ground is cut, so clear stays clear.
        rgba[rgba[..., 3] < 4] = 0
        Image.fromarray(rgba, "RGBA").save(out / path.name)


if __name__ == "__main__":
    cmd, *dirs = sys.argv[1:]
    {"split": split, "join": join}[cmd](*map(Path, dirs))
