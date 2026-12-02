"""Score how well her 60 fps frames connect: hitches (stop then snap) and ghosts (dissolves, double images).

The frames are f0000.png .. f{5n-1}.png, drawing k at frame 5k, four in-betweens after it. For each pair of drawings
(frames 5k .. 5k+5, the last pair wrapping to frame 0):

  steps   the change between each two frames shown one after the other: mean |a - b| of the premultiplied RGBA,
          both blurred (sigma 2 px at 1x) so a small shift reads as a small change. Five steps per pair.
  hitch   the largest step over the mean of the five, for a pair that moves at all. Evenly spaced in-betweens
          give about 1; a hold then a snap (A A A B B) gives up to 5; A .2 .2 .8 .8 about 3.
  holds   in-betweens identical to the frame before (where the two drawings differ).
  ghost   per in-between F: how much of F neither drawing explains. Each drawing is warped onto F with OpenCV's
          DIS optical flow (F -> drawing), and each pixel keeps the smaller of the two errors. A clean in-between
          is one or the other drawing moved, so the error stays small; a dissolve (a blink faded, a body seen
          twice) is half of each, and neither explains it. Reported as the area (px at 1x) where that error is
          over 48 levels of 255, inside her silhouette.

Writes <out>.json with every pair's numbers and a summary.
usage: python -I judge.py <frames dir> <out.json> [--pairs 0-417]
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

GROUND = 128.0  # grey ground for the flow, so neither her dark skirt nor her white sleeves vanish
ERR = 48.0
MOVES = 1.0  # mean step (x1000) under which a pair counts as still


def load(path: Path, scale: float) -> np.ndarray:
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    im = cv2.cvtColor(im, cv2.COLOR_BGRA2RGBA).astype(np.float32)
    if scale != 1:
        im = cv2.resize(im, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return im


def premult(im: np.ndarray) -> np.ndarray:
    a = im[..., 3:4] / 255
    return np.concatenate([im[..., :3] * a, im[..., 3:4]], axis=2)


def on_grey(im: np.ndarray) -> np.ndarray:
    a = im[..., 3:4] / 255
    return im[..., :3] * a + GROUND * (1 - a)


def grey8(rgb: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(np.clip(rgb, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)


def step(a: np.ndarray, b: np.ndarray) -> float:
    pa = cv2.GaussianBlur(premult(a), (0, 0), 2)
    pb = cv2.GaussianBlur(premult(b), (0, 0), 2)
    return float(np.abs(pa - pb).mean()) * 1000 / 255


DIS = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)


def warp_onto(f_grey: np.ndarray, src_rgb: np.ndarray, src_grey: np.ndarray, src_a: np.ndarray):
    flow = DIS.calc(f_grey, src_grey, None)
    h, w = f_grey.shape
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    mx, my = gx + flow[..., 0], gy + flow[..., 1]
    rgb = cv2.remap(src_rgb, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    a = cv2.remap(src_a, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return rgb, a


def ghost(f: np.ndarray, a: np.ndarray, b: np.ndarray) -> tuple[float, np.ndarray]:
    fr, ar, br = on_grey(f), on_grey(a), on_grey(b)
    fg = grey8(fr)
    errs = []
    for src, srgb in ((a, ar), (b, br)):
        wr, wa = warp_onto(fg, srgb, grey8(srgb), src[..., 3])
        e = np.abs(fr - wr).max(axis=2)
        e = np.maximum(e, np.abs(f[..., 3] - wa))
        errs.append(e)
    err = np.minimum(errs[0], errs[1])
    inside = f[..., 3] > 32
    bad = (err > ERR) & inside
    # Open by one pixel: lone pixels along an edge are flow noise, not a ghost.
    bad = cv2.morphologyEx(bad.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)).astype(bool)
    return float(bad.sum()), bad


def main() -> None:
    args = sys.argv[1:]
    src, out = Path(args[0]), Path(args[1])
    total = len(list(src.glob("f*.png")))
    n = total // 5
    lo, hi = 0, n - 1
    if "--pairs" in args:
        lo, hi = map(int, args[args.index("--pairs") + 1].split("-"))
    first = load(src / "f0000.png", 1)
    scale = 0.5 if first.shape[1] > 200 else 1.0
    frame = lambda j: load(src / f"f{j % total:04d}.png", scale)
    pairs = []
    for k in range(lo, hi + 1):
        fs = [frame(5 * k + i) for i in range(6)]
        steps = [step(fs[i], fs[i + 1]) for i in range(5)]
        mean = sum(steps) / 5
        same = np.array_equal(fs[0], fs[5])
        holds = 0 if same else sum(1 for i in range(1, 5) if np.array_equal(fs[i], fs[i - 1]))
        ghosts = [ghost(fs[i], fs[0], fs[5])[0] for i in range(1, 5)]
        pairs.append(
            {
                "pair": k,
                "steps": [round(s, 2) for s in steps],
                "mean": round(mean, 2),
                "hitch": round(max(steps) / mean, 2) if mean >= MOVES else None,
                "holds": holds,
                "ghost": [round(g) for g in ghosts],
            }
        )
        if k % 50 == 0:
            print(k, file=sys.stderr)
    hitches = [p["hitch"] for p in pairs if p["hitch"] is not None]
    ghosts = [g for p in pairs for g in p["ghost"]]
    summary = {
        "pairs": len(pairs),
        "moving": len(hitches),
        "hitch>2": sum(h > 2 for h in hitches),
        "hitch>1.5": sum(h > 1.5 for h in hitches),
        "hitch_p50": float(np.percentile(hitches, 50)),
        "hitch_p95": float(np.percentile(hitches, 95)),
        "hitch_max": max(hitches),
        "holds": sum(p["holds"] for p in pairs),
        "pairs_with_holds": sum(p["holds"] > 0 for p in pairs),
        "ghost_p50": float(np.percentile(ghosts, 50)),
        "ghost_p95": float(np.percentile(ghosts, 95)),
        "ghost_max": max(ghosts),
    }
    Path(out).write_text(json.dumps({"summary": summary, "pairs": pairs}, indent=0))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
