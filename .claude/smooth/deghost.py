"""Turn an in-between's dissolves into clean snaps: where neither drawing explains a pixel of RIFE's in-between (a
blink faded, a limb seen twice), put back the nearer drawing, warped onto the in-between's shape.

For an in-between F at time t between drawings A and B: warp A and B onto F (OpenCV DIS flow, F -> drawing, on a
grey ground), take the pixels neither explains (judge.ghost), grow and feather that mask, and fill it from the warp
of A when t < .5, of B after. So a blink closes in one frame at the middle of the pair, like an animator's, and a
body part RIFE drew twice is drawn once, moving with the rest.

usage: python -I deghost.py <in dir: f0000.png .. 5n-1, drawings at 5k> <out dir> [--pairs a-b]
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import judge  # noqa: E402

GROW = 3  # px at 2x the mask grows by, so a ghost's soft edge goes too
FEATHER = 2.0


def warp_rgba(f: np.ndarray, src: np.ndarray) -> np.ndarray:
    """src (RGBA) warped onto f's shape."""
    fg = judge.grey8(judge.on_grey(f))
    flow = judge.DIS.calc(fg, judge.grey8(judge.on_grey(src)), None)
    h, w = fg.shape
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    pm = judge.premult(src)
    out = cv2.remap(pm, gx + flow[..., 0], gy + flow[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    return out  # premultiplied


def unpremult(pm: np.ndarray) -> np.ndarray:
    a = pm[..., 3:4] / 255
    rgb = np.where(a > 1 / 255, pm[..., :3] / np.maximum(a, 1e-6), 0)
    return np.concatenate([np.clip(rgb, 0, 255), pm[..., 3:4]], axis=2)


def fix(f: np.ndarray, a: np.ndarray, b: np.ndarray, t: float) -> tuple[np.ndarray, float]:
    area, bad = judge.ghost(f, a, b)
    if area == 0:
        return f, 0.0
    mask = cv2.dilate(bad.astype(np.uint8), np.ones((2 * GROW + 1, 2 * GROW + 1), np.uint8)).astype(np.float32)
    mask = cv2.GaussianBlur(mask, (0, 0), FEATHER)[..., None]
    side = warp_rgba(f, a if t < 0.5 else b)
    out = judge.premult(f) * (1 - mask) + side * mask
    return unpremult(out), area


def main() -> None:
    args = sys.argv[1:]
    src, out = Path(args[0]), Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    total = len(list(src.glob("f*.png")))
    n = total // 5
    lo, hi = 0, n - 1
    if "--pairs" in args:
        lo, hi = map(int, args[args.index("--pairs") + 1].split("-"))
    for k in range(lo, hi + 1):
        fs = [judge.load(src / f"f{(5 * k + i) % total:04d}.png", 1) for i in range(6)]
        cv2.imwrite(str(out / f"f{5 * k:04d}.png"), cv2.cvtColor(fs[0].astype(np.uint8), cv2.COLOR_RGBA2BGRA))
        for i in range(1, 5):
            g, _ = fix(fs[i], fs[0], fs[5], i / 5)
            cv2.imwrite(str(out / f"f{5 * k + i:04d}.png"),
                        cv2.cvtColor(np.rint(g).astype(np.uint8), cv2.COLOR_RGBA2BGRA))


if __name__ == "__main__":
    main()
