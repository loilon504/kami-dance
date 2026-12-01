"""Keep the in-betweens that came out clean; where RIFE ghosted (a fast turn), stand in nearer drawings.

A ghosted in-between shows two half-clear girls: many more partly clear pixels than the drawings either side.
Per pair of drawings A, B and its in-betweens at t = .2 .4 .6 .8:
  all four clean        A .2 .4 .6 .8
  only .2 and .8 clean  A .2 .2 .8 .8
  else                  A  A  A  B  B   (the nearer drawing, as at 12 a second)
so the dance never steps back. Also clears the two outer columns and rows, where RIFE leaves haze.

usage: python -I pick.py <in dir: f0000.png .. 5n-1> <out dir> [--max-excess 0.11]
Prints how many pairs went each way and writes <out dir>/../pick.json (pair -> choice).
"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def partial(alpha: np.ndarray) -> float:
    solid = int((alpha >= 235).sum())
    part = int(((alpha >= 24) & (alpha < 235)).sum())
    return part / max(1, solid + part)


def main() -> None:
    args = sys.argv[1:]
    src, out = Path(args[0]), Path(args[1])
    limit = float(args[args.index("--max-excess") + 1]) if "--max-excess" in args else 0.11
    total = len(list(src.glob("f*.png")))
    pairs = total // 5
    out.mkdir(parents=True, exist_ok=True)
    rgba = lambda j: np.array(Image.open(src / f"f{j % total:04d}.png").convert("RGBA"))
    choices = {}
    for k in range(pairs):
        frames = {i: rgba(5 * k + i) for i in range(6)}
        base = max(partial(frames[0][..., 3]), partial(frames[5][..., 3]))
        excess = {i: partial(frames[i][..., 3]) - base for i in range(1, 5)}
        if all(excess[i] <= limit for i in range(1, 5)):
            choice, order = "all", [0, 1, 2, 3, 4]
        elif excess[1] <= limit and excess[4] <= limit:
            choice, order = "ends", [0, 1, 1, 4, 4]
        else:
            choice, order = "keys", [0, 0, 0, 5, 5]
        choices[k] = choice
        for slot, i in enumerate(order):
            frame = frames[i].copy()
            if i not in (0, 5):
                frame[:2] = 0
                frame[-2:] = 0
                frame[:, :2] = 0
                frame[:, -2:] = 0
            Image.fromarray(frame, "RGBA").save(out / f"f{5 * k + slot:04d}.png")
    (out.parent / "pick.json").write_text(json.dumps(choices))
    counts = {c: list(choices.values()).count(c) for c in ("all", "ends", "keys")}
    print(json.dumps({"pairs": pairs, **counts}))


if __name__ == "__main__":
    main()
