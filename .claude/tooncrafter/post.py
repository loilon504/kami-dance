"""From ToonCrafter's 16 frames of a pair (toon.py's raw/) to the pair's four in-betweens, two fixes:

residual  ToonCrafter's frames 0 and 15 are its own drawing of the pair's drawings A and B, a little off (VAE
          colours, the 512 x 320 round trip, the key): 1-2 levels a pixel, as big as a whole step of a pair that
          barely moves. Every frame i gets (1 - i/15) of A's offset and i/15 of B's, each warped onto frame i by
          DIS optical flow (frame i -> 0, frame i -> 15, on grey as deghost.py), so the run starts at A and ends at B.
spacing   which 4 of frames 1..14 to keep. even: 3 6 9 12 (t = .2 .4 .6 .8). arc: those nearest .2 .4 .6 .8 of
          the way along the run, counting smoothness.py's steps, so the model's own uneven timing (a turn done in
          two frames) is spread out as evenly as its frames allow.

usage: python -I post.py <frames 2x dir> <run dir> <out dir> --pairs 107,108 [--spacing arc|even] [--no-residual]
         [--keep 7,8]   (a held-out run, toon.py --heldout: its ends are meta's from/to; writes h{k}-{i}.png of those)
  writes <out>/<k>/f{5k+j}.png (j = 1..4), <out>/<k>/all/{00..15}.png (the 16 frames after the residual), meta.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
sys.path.insert(0, str(here.parents[1] / "tools"))
import deghost  # noqa: E402
import key  # noqa: E402
import smoothness  # noqa: E402
import toon  # noqa: E402


def flow_warp(f: np.ndarray, src: np.ndarray, field: np.ndarray) -> np.ndarray:
    """`field` (in src's place) warped onto f's shape: flow from f to src."""
    flow = deghost.DIS.calc(deghost.grey8(deghost.on_grey(f)), deghost.grey8(deghost.on_grey(src)), None)
    h, w = flow.shape[:2]
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    return cv2.remap(field, gx + flow[..., 0], gy + flow[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)


def step(a: np.ndarray, b: np.ndarray) -> float:
    def small(im):
        return cv2.resize(im, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    return float(np.abs(smoothness.blurred(small(a)) - smoothness.blurred(small(b))).mean()) * 1000 / 255


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("frames", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--spacing", default="arc")
    ap.add_argument("--no-residual", action="store_true")
    ap.add_argument("--keep", default=None)
    args = ap.parse_args()
    n = len(list(args.frames.glob("f*.png"))) // 5
    for k in [int(p) for p in args.pairs.split(",")]:
        src = args.run / str(k)
        meta = json.loads((src / "meta.json").read_text())
        m = np.array(meta["affine"], np.float64)
        a = toon.load(args.frames / f"f{5 * meta.get('from', k):04d}.png")
        b = toon.load(args.frames / f"f{5 * meta.get('to', (k + 1) % n):04d}.png")
        size = (a.shape[1], a.shape[0])
        ks = [toon.to_frame(key.key(toon.load(src / "raw" / f"{i:02d}.png")[..., :3]), m, size) for i in range(16)]
        if not args.no_residual:
            d0 = toon.premult(a) - toon.premult(ks[0])
            d15 = toon.premult(b) - toon.premult(ks[15])
            fixed = [a]
            for i in range(1, 15):
                t = i / 15
                pm = toon.premult(ks[i]) + (1 - t) * flow_warp(ks[i], ks[0], d0) + t * flow_warp(ks[i], ks[15], d15)
                pm[..., 3] = np.clip(pm[..., 3], 0, 255)
                pm[..., :3] = np.clip(pm[..., :3], 0, pm[..., 3:4])
                out = toon.unpremult(pm)
                out[out[..., 3] < 4] = 0
                fixed.append(out)
            ks = fixed + [b]
        steps = [step(ks[i], ks[i + 1]) for i in range(15)]
        if args.spacing == "even":
            pick = [3, 6, 9, 12]
        else:
            cum = np.concatenate([[0], np.cumsum(steps)]) / max(sum(steps), 1e-6)
            pick, last = [], 0
            for j, target in enumerate((0.2, 0.4, 0.6, 0.8)):
                lo, hi = last + 1, 14 - (3 - j)
                i = min(range(lo, hi + 1), key=lambda i: abs(cum[i] - target))
                pick.append(i)
                last = i
        d = args.out / str(k)
        (d / "all").mkdir(parents=True, exist_ok=True)
        for i, f in enumerate(ks):
            toon.save(d / "all" / f"{i:02d}.png", f)
        if args.keep:
            for i in map(int, args.keep.split(",")):
                toon.save(d / f"h{k:04d}-{i:02d}.png", ks[i])
        else:
            for j, i in enumerate(pick):
                toon.save(d / f"f{5 * k + j + 1:04d}.png", ks[i])
        info = {"pair": k, "pick": pick, "steps16": [round(s, 2) for s in steps], "residual": not args.no_residual,
                "spacing": args.spacing}
        (d / "meta.json").write_text(json.dumps(info))
        print(json.dumps(info), flush=True)


if __name__ == "__main__":
    main()
