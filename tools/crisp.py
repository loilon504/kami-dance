"""Make each in-between as crisp as the drawings around it.

RIFE's in-betweens come out softer than the drawings (Tenengrad, the mean squared Sobel gradient, 0.75 to 0.85 of
theirs, softest mid-pair), so at 60 frames a second her lines went crisp, soft, soft, soft, soft, crisp twelve
times a second. Each in-between at t gets an unsharp mask on its premultiplied RGBA (the silhouette sharpens with
the colour), its amount found by bisection so its Tenengrad, on a grey ground, reaches TARGET of the drawings' at t,
lerped; at most MAX_AMOUNT, so a frame soft for its own reason is not pushed into halos. Drawings pass unchanged.

usage: python -I crisp.py <in dir: f0000.png .. f{5n-1}.png, drawing k at 5k> <out dir> [--pairs a-b]
"""
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

TARGET = 0.97
SIGMA = 1.2  # px at 2x
MAX_AMOUNT = 1.5
STEPS = 8


def load(path: Path) -> np.ndarray:
    return cv2.cvtColor(cv2.imread(str(path), cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA).astype(np.float32)


def save(path: Path, rgba: np.ndarray) -> None:
    out = np.rint(np.clip(rgba, 0, 255)).astype(np.uint8)
    cv2.imwrite(str(path), cv2.cvtColor(out, cv2.COLOR_RGBA2BGRA))


def tenengrad(im: np.ndarray) -> float:
    a = im[..., 3:4] / 255
    g = cv2.cvtColor(np.clip(im[..., :3] * a + 128 * (1 - a), 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    g = g.astype(np.float32)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    return float((gx * gx + gy * gy).mean())


def sharpen(im: np.ndarray, amount: float) -> np.ndarray:
    a = im[..., 3:4] / 255
    pm = np.concatenate([im[..., :3] * a, im[..., 3:4]], axis=2)
    pm = pm + amount * (pm - cv2.GaussianBlur(pm, (0, 0), SIGMA))
    alpha = np.clip(pm[..., 3:4], 0, 255)
    rgb = np.clip(pm[..., :3], 0, alpha)
    an = alpha / 255
    out = np.concatenate([np.where(an > 1 / 255, rgb / np.maximum(an, 1e-6), 0), alpha], axis=2)
    out[out[..., 3] < 4] = 0
    return out


def crisp(f: np.ndarray, target: float) -> np.ndarray:
    if tenengrad(f) >= target:
        return f
    lo, hi = 0.0, MAX_AMOUNT
    for _ in range(STEPS):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if tenengrad(sharpen(f, mid)) < target else (lo, mid)
    return sharpen(f, hi)


def run(job: tuple[Path, Path, int, int]) -> None:
    src, out, k, total = job
    frames = [load(src / f"f{(5 * k + i) % total:04d}.png") for i in range(6)]
    ta, tb = tenengrad(frames[0]), tenengrad(frames[5])
    save(out / f"f{5 * k:04d}.png", frames[0])
    for i in range(1, 5):
        t = i / 5
        save(out / f"f{5 * k + i:04d}.png", crisp(frames[i], TARGET * (ta * (1 - t) + tb * t)))


def main() -> None:
    args = sys.argv[1:]
    src, out = Path(args[0]), Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    total = len(list(src.glob("f*.png")))
    lo, hi = 0, total // 5 - 1
    if "--pairs" in args:
        lo, hi = map(int, args[args.index("--pairs") + 1].split("-"))
    with Pool() as pool:
        pool.map(run, [(src, out, k, total) for k in range(lo, hi + 1)])


if __name__ == "__main__":
    main()
