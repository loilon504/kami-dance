"""RIFE's own frames, re-timed: of a pair's 16 frames at t = i/15 (rife16.py, deghost16.py), keep the four nearest
.2 .4 .6 .8 of the way along the pair's motion (smoothness.py's steps), as post.py's arc spacing does for ToonCrafter.
A pair whose change comes all at once (a blink, a hand flicking out) gets its four in-betweens spread over that change.
Every frame is RIFE's, so it looks no less like the drawings than RIFE does; only the timing moves.

usage: python -I retime.py <frames 2x dir> <16-frame dir> <out dir> --pairs 303,307
  writes <out>/<k>/f{5k+j}.png (j = 1..4) and <out>/<k>/meta.json (pick, steps16)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import post  # noqa: E402
import toon  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("frames", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--pairs", required=True)
    args = ap.parse_args()
    for k in [int(p) for p in args.pairs.split(",")]:
        ks = [toon.load(args.run / str(k) / f"{i:02d}.png") for i in range(16)]
        steps = [post.step(ks[i], ks[i + 1]) for i in range(15)]
        cum = np.concatenate([[0], np.cumsum(steps)]) / max(sum(steps), 1e-6)
        pick, last = [], 0
        for j, target in enumerate((0.2, 0.4, 0.6, 0.8)):
            i = min(range(last + 1, 14 - (3 - j) + 1), key=lambda i: abs(cum[i] - target))
            pick.append(i)
            last = i
        d = args.out / str(k)
        d.mkdir(parents=True, exist_ok=True)
        for j, i in enumerate(pick):
            toon.save(d / f"f{5 * k + j + 1:04d}.png", ks[i])
        info = {"pair": k, "pick": pick, "steps16": [round(s, 2) for s in steps]}
        (d / "meta.json").write_text(json.dumps(info))
        print(json.dumps(info), flush=True)


if __name__ == "__main__":
    main()
