"""Clean RIFE's in-betweens where it dissolved one drawing into the next, and keep every one of them.

Where two drawings differ in content, not in place (a blink, a head turning, a limb that swings far), RIFE fades
one into the other: half-closed and half-open eyes at once, a leg seen twice. Dropping such in-betweens for the
drawings (0.10.0) made her stand still for three frames and then jump; keeping them showed the fade. Here each
in-between F at time t between drawings A and B keeps what A or B explains, and the rest is put back from the
nearer drawing, warped onto F's shape:

  1. warp A and B onto F: OpenCV DIS optical flow from F to each, on a grey ground so neither her dark skirt nor
     her white sleeves vanish;
  2. a pixel is unexplained where neither warp comes within ERR of F (colour or alpha), inside her silhouette;
     lone pixels along edges (flow noise) are opened away;
  3. that mask, grown by GROW px and feathered, is filled from the warp of A when t < .5, of B after.

So a blink closes in one frame at the middle of the pair, as an animator times it, and a body part RIFE drew twice
is drawn once, moving with the rest. A turn from front to back keeps one cut mid-pair while her body moves on.

usage: python -I deghost.py <in dir: f0000.png .. f{5n-1}.png, drawing k at 5k> <out dir> [--pairs a-b]
"""
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

GROUND = 128.0
ERR = 48.0  # levels of 255
GROW = 3  # px at 2x
FEATHER = 2.0  # px, Gaussian sigma
DIS = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)


def load(path: Path) -> np.ndarray:
    return cv2.cvtColor(cv2.imread(str(path), cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA).astype(np.float32)


def save(path: Path, rgba: np.ndarray) -> None:
    out = np.rint(np.clip(rgba, 0, 255)).astype(np.uint8)
    cv2.imwrite(str(path), cv2.cvtColor(out, cv2.COLOR_RGBA2BGRA))


def premult(im: np.ndarray) -> np.ndarray:
    return np.concatenate([im[..., :3] * im[..., 3:4] / 255, im[..., 3:4]], axis=2)


def unpremult(pm: np.ndarray) -> np.ndarray:
    a = pm[..., 3:4] / 255
    rgb = np.where(a > 1 / 255, pm[..., :3] / np.maximum(a, 1e-6), 0)
    return np.concatenate([np.clip(rgb, 0, 255), pm[..., 3:4]], axis=2)


def on_grey(im: np.ndarray) -> np.ndarray:
    a = im[..., 3:4] / 255
    return im[..., :3] * a + GROUND * (1 - a)


def grey8(rgb: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(np.clip(rgb, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)


def warped(f: np.ndarray, src: np.ndarray) -> np.ndarray:
    """src, premultiplied, warped onto f's shape."""
    fg = grey8(on_grey(f))
    flow = DIS.calc(fg, grey8(on_grey(src)), None)
    h, w = fg.shape
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    return cv2.remap(premult(src), gx + flow[..., 0], gy + flow[..., 1], cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_CONSTANT)


def unexplained(f: np.ndarray, wa: np.ndarray, wb: np.ndarray) -> np.ndarray:
    fr = on_grey(f)
    errs = []
    for w in (wa, wb):
        u = unpremult(w)
        e = np.abs(fr - on_grey(u)).max(axis=2)
        errs.append(np.maximum(e, np.abs(f[..., 3] - w[..., 3])))
    bad = (np.minimum(errs[0], errs[1]) > ERR) & (f[..., 3] > 32)
    return cv2.morphologyEx(bad.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))


def fix(f: np.ndarray, a: np.ndarray, b: np.ndarray, t: float) -> np.ndarray:
    wa, wb = warped(f, a), warped(f, b)
    bad = unexplained(f, wa, wb)
    if not bad.any():
        return f
    mask = cv2.dilate(bad, np.ones((2 * GROW + 1, 2 * GROW + 1), np.uint8)).astype(np.float32)
    mask = cv2.GaussianBlur(mask, (0, 0), FEATHER)[..., None]
    return unpremult(premult(f) * (1 - mask) + (wa if t < 0.5 else wb) * mask)


def run(job: tuple[Path, Path, int, int]) -> None:
    src, out, k, total = job
    frames = [load(src / f"f{(5 * k + i) % total:04d}.png") for i in range(6)]
    save(out / f"f{5 * k:04d}.png", frames[0])
    for i in range(1, 5):
        save(out / f"f{5 * k + i:04d}.png", fix(frames[i], frames[0], frames[5], i / 5))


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
