"""Make each in-between as crisp as the drawings around it, so her lines do not go soft four frames in five.

RIFE's in-betweens come out softer than the drawings (Tenengrad 0.75 to 0.85 of theirs), so at 60 fps her lines go
crisp, soft, soft, soft, soft, crisp twelve times a second. Each in-between at t gets an unsharp mask (premultiplied
RGBA, so the silhouette sharpens with the colour) whose amount is found by bisection to bring its Tenengrad to
TARGET of the drawings' at t, lerped; never more than MAX_AMOUNT, so a frame that is soft for a reason (a smear) is
not pushed into halos.

usage: python -I crisp.py <in dir> <out dir> [--pairs a-b] [--target 0.97]
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import judge2  # noqa: E402

SIGMA = 1.2  # px at 2x
MAX_AMOUNT = 1.5


def save(path: Path, im: np.ndarray) -> None:
    cv2.imwrite(str(path), cv2.cvtColor(np.rint(np.clip(im, 0, 255)).astype(np.uint8), cv2.COLOR_RGBA2BGRA))


def sharpen(im: np.ndarray, amount: float) -> np.ndarray:
    a = im[..., 3:4] / 255
    pm = np.concatenate([im[..., :3] * a, im[..., 3:4]], axis=2)
    out = pm + amount * (pm - cv2.GaussianBlur(pm, (0, 0), SIGMA))
    alpha = np.clip(out[..., 3:4], 0, 255)
    rgb = np.clip(out[..., :3], 0, alpha)
    an = alpha / 255
    rgb = np.where(an > 1 / 255, rgb / np.maximum(an, 1e-6), 0)
    res = np.concatenate([rgb, alpha], axis=2)
    res[res[..., 3] < 4] = 0
    return res


def crisp(f: np.ndarray, target: float) -> np.ndarray:
    if judge2.tenengrad(f) >= target:
        return f
    lo, hi = 0.0, MAX_AMOUNT
    for _ in range(8):
        mid = (lo + hi) / 2
        if judge2.tenengrad(sharpen(f, mid)) < target:
            lo = mid
        else:
            hi = mid
    return sharpen(f, hi)


def main() -> None:
    args = sys.argv[1:]
    src, out = Path(args[0]), Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    total = len(list(src.glob("f*.png")))
    lo, hi = 0, total // 5 - 1
    if "--pairs" in args:
        lo, hi = map(int, args[args.index("--pairs") + 1].split("-"))
    level = float(args[args.index("--target") + 1]) if "--target" in args else 0.97
    for k in range(lo, hi + 1):
        fs = [judge2.load(src / f"f{(5 * k + i) % total:04d}.png") for i in range(6)]
        ta, tb = judge2.tenengrad(fs[0]), judge2.tenengrad(fs[5])
        save(out / f"f{5 * k:04d}.png", fs[0])
        for i in range(1, 5):
            t = i / 5
            save(out / f"f{5 * k + i:04d}.png", crisp(fs[i], level * (ta * (1 - t) + tb * t)))


if __name__ == "__main__":
    main()
