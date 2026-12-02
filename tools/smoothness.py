"""Check that her 60 fps frames connect: no stop-and-snap, no fade, no soft-crisp pulse. Exit 1 when one is back.

For each pair of drawings (frames 5k .. 5k+5, the last pair wrapping to frame 0), at 1x:
  steps    the change between each two frames shown in turn: mean |a - b| of the premultiplied RGBA, both blurred
           (sigma 2 px) so a small shift reads as a small change. Five per pair.
  hitch    the largest step over the mean of the five, for a pair that moves (mean over MOVES): evenly spaced
           in-betweens give about 1, a hold then a snap (A A A B B) up to 5.
  holds    in-betweens the same as the frame before, where the pair's drawings differ.
  excess   partly clear pixels of an in-between over its drawings' (a body seen twice is two half-clear girls).
  crisp    an in-between's Tenengrad (mean squared Sobel gradient, grey ground) over its drawings', lerped at t.
Fails on any hold, a hitch over MAX_HITCH, more than MAX_FADES in-betweens with excess over FADE, or in-betweens at
some position of the pair softer than MIN_CRISP of the drawings on average. 0.10.0's frames fail on holds (154) and
softness (.91), RIFE's raw ones on fades (171) and softness (.87). Prints a JSON summary; --json OUT also writes every
pair's numbers.

usage: python -I smoothness.py <dir: f0000.png .. f{5n-1}.png, drawing k at 5k> [--json OUT]
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

MOVES = 1.0
MAX_HITCH = 3.0
FADE = 0.11
MAX_FADES = 5
MIN_CRISP = 0.95


def load(path: Path) -> np.ndarray:
    im = cv2.cvtColor(cv2.imread(str(path), cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA).astype(np.float32)
    if im.shape[1] > 200:
        im = cv2.resize(im, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    return im


def blurred(im: np.ndarray) -> np.ndarray:
    pm = np.concatenate([im[..., :3] * im[..., 3:4] / 255, im[..., 3:4]], axis=2)
    return cv2.GaussianBlur(pm, (0, 0), 2)


def partial(alpha: np.ndarray) -> float:
    solid = int((alpha >= 235).sum())
    part = int(((alpha >= 24) & (alpha < 235)).sum())
    return part / max(1, solid + part)


def tenengrad(im: np.ndarray) -> float:
    a = im[..., 3:4] / 255
    g = cv2.cvtColor(np.clip(im[..., :3] * a + 128 * (1 - a), 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    g = g.astype(np.float32)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    return float((gx * gx + gy * gy).mean())


def pair(job: tuple[Path, int, int]) -> dict:
    src, k, total = job
    fs = [load(src / f"f{(5 * k + i) % total:04d}.png") for i in range(6)]
    bl = [blurred(f) for f in fs]
    steps = [float(np.abs(bl[i] - bl[i + 1]).mean()) * 1000 / 255 for i in range(5)]
    mean = sum(steps) / 5
    same = np.array_equal(fs[0], fs[5])
    base = max(partial(fs[0][..., 3]), partial(fs[5][..., 3]))
    ta, tb = tenengrad(fs[0]), tenengrad(fs[5])
    return {
        "pair": k,
        "steps": [round(s, 2) for s in steps],
        "hitch": round(max(steps) / mean, 2) if mean >= MOVES else None,
        "holds": 0 if same else sum(np.array_equal(fs[i], fs[i - 1]) for i in range(1, 5)),
        "excess": [round(partial(fs[i][..., 3]) - base, 3) for i in range(1, 5)],
        "crisp": [round(tenengrad(fs[i]) / max(1e-6, ta * (1 - i / 5) + tb * i / 5), 3) for i in range(1, 5)],
    }


def main() -> None:
    args = sys.argv[1:]
    src = Path(args[0])
    total = len(list(src.glob("f*.png")))
    with Pool() as pool:
        pairs = pool.map(pair, [(src, k, total) for k in range(total // 5)])
    hitches = [p["hitch"] for p in pairs if p["hitch"] is not None]
    excess = [e for p in pairs for e in p["excess"]]
    by_pos = [round(float(np.mean([p["crisp"][i] for p in pairs])), 3) for i in range(4)]
    summary = {
        "pairs": len(pairs),
        "holds": int(sum(p["holds"] for p in pairs)),
        "hitch_p95": round(float(np.percentile(hitches, 95)), 2),
        "hitch_max": max(hitches),
        "hitch>2": sum(h > 2 for h in hitches),
        "fades": sum(e > FADE for e in excess),
        "crisp_by_position": by_pos,
    }
    summary["pass"] = (summary["holds"] == 0 and summary["hitch_max"] <= MAX_HITCH and summary["fades"] <= MAX_FADES
                       and min(by_pos) >= MIN_CRISP)
    if "--json" in args:
        Path(args[args.index("--json") + 1]).write_text(json.dumps({"summary": summary, "pairs": pairs}))
    print(json.dumps(summary))
    sys.exit(0 if summary["pass"] else 1)


if __name__ == "__main__":
    main()
