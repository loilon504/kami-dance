"""A second judge, sharing no code or idea with deghost.py: no optical flow.

Per in-between F at t between drawings A and B:
  excess  partly clear pixels over the drawings' (0.10.0's pick.py measure): a body seen twice shows two half-clear
          girls, so many more partly clear pixels. 0.10.0 dropped an in-between over 0.11.
  sharp   F's Tenengrad (mean squared Sobel gradient, on a grey ground) over the drawings' at t, lerped: a dissolve
          halves each line's contrast, a blur softens it, both lower it; 1 is as crisp as the drawings.
Also the profile of `sharp` by position in the pair: a dip in the middle every pair is a 12 Hz soft-crisp pulse.

usage: python -I judge2.py <frames dir> [--pairs a-b]
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))


def load(path: Path) -> np.ndarray:
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    return cv2.cvtColor(im, cv2.COLOR_BGRA2RGBA).astype(np.float32)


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


def main() -> None:
    args = sys.argv[1:]
    src = Path(args[0])
    total = len(list(src.glob("f*.png")))
    n = total // 5
    lo, hi = 0, n - 1
    if "--pairs" in args:
        lo, hi = map(int, args[args.index("--pairs") + 1].split("-"))
    excess, sharp = [], []
    for k in range(lo, hi + 1):
        fs = [load(src / f"f{(5 * k + i) % total:04d}.png") for i in range(6)]
        base = max(partial(fs[0][..., 3]), partial(fs[5][..., 3]))
        ta, tb = tenengrad(fs[0]), tenengrad(fs[5])
        for i in range(1, 5):
            t = i / 5
            excess.append(partial(fs[i][..., 3]) - base)
            sharp.append(tenengrad(fs[i]) / max(1e-6, ta * (1 - t) + tb * t))
    excess, sharp = np.array(excess), np.array(sharp)
    print(json.dumps({
        "frames": len(excess),
        "excess>0.11": int((excess > 0.11).sum()),
        "excess_p95": round(float(np.percentile(excess, 95)), 3),
        "sharp_mean": round(float(sharp.mean()), 3),
        "sharp_p5": round(float(np.percentile(sharp, 5)), 3),
        "sharp<0.7": int((sharp < 0.7).sum()),
        "sharp_by_pos": [round(float(sharp[i::4].mean()), 3) for i in range(4)],
    }))


if __name__ == "__main__":
    main()
