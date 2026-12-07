"""Key a picture of her on a flat KEY ground back to clear-ground RGBA (a known-ground matte).

A pixel I is a * F + (1 - a) * G, G the ground: G is the median of the pixels within NEAR of KEY (a model's ground is
not exactly KEY, and is flat: within 10 levels of its median in ToonCrafter's output). Ground is every pixel within
GROUND of G: none of her colours comes that near the sky-blue KEY (her solid pixels are 45 or more away). Only in a
band BAND px wide along the ground can a pixel be partly clear: there F is the nearest pixel of her core (further
than BAND from the ground, or further than CORE from G), a = (I - G).(F - G) / |F - G|^2, and F = G + (I - G) / a.
Everything else of her is solid, so a pale bluish shade inside her sleeves is not keyed into a hole. Alpha under CUT
is clear, over 1 - CUT solid.

usage: python -I key.py selftest <frames 2x dir> <drawing>...   key's round trip alone (no model): canvas, key, back
"""
from __future__ import annotations

import sys
from pathlib import Path

import cv2
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np

KEY = (120.0, 200.0, 255.0)  # sky blue: ToonCrafter keeps her look on it (on green it draws another girl)
NEAR = 40.0
GROUND = 30.0
BAND = 2  # px at the canvas
CORE = 240.0  # px this far from the ground in colour are solid even in the band (her outline); tuned on the drawings
CUT = 0.04


def key(rgb: np.ndarray) -> np.ndarray:
    rgb = rgb.astype(np.float32)
    k = np.array(KEY, np.float32)
    near = np.linalg.norm(rgb - k, axis=2) < NEAR
    g = np.median(rgb[near], axis=0) if near.sum() > 100 else k
    d = rgb - g
    dist = np.linalg.norm(d, axis=2)
    ground = (dist < GROUND).astype(np.uint8)
    if not ground.any():
        return np.concatenate([rgb, np.full(rgb.shape[:2] + (1,), 255, np.float32)], axis=2)
    from_ground = cv2.distanceTransform(1 - ground, cv2.DIST_L2, 3)
    core = ((from_ground > BAND) | (dist > CORE)) & (ground == 0)
    band = (ground == 0) & ~core
    if not core.any():
        return np.zeros(rgb.shape[:2] + (4,), np.float32)
    # Each pixel's nearest core pixel: distance transform labels over the non-core.
    core8 = core.astype(np.uint8)
    _, labels = cv2.distanceTransformWithLabels(1 - core8, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(core8)
    pos = np.zeros((labels.max() + 1, 2), np.int64)
    pos[labels[ys, xs]] = np.stack([ys, xs], 1)
    p = pos[labels]
    fg = rgb[p[..., 0], p[..., 1]] - g
    a = np.clip((d * fg).sum(2) / np.maximum((fg * fg).sum(2), 1.0), 0, 1)
    a = np.where(core, 1.0, np.where(band, a, 0.0))
    a = np.where(a < CUT, 0.0, np.where(a > 1 - CUT, 1.0, a))
    colour = np.where(a[..., None] > 0, g + d / np.maximum(a[..., None], 1e-3), 0)
    colour = np.where(core[..., None], rgb, colour)
    return np.concatenate([np.clip(colour, 0, 255), a[..., None] * 255], axis=2)


def selftest(frames: Path, drawings: list[int]) -> None:
    import toon

    for k in drawings:
        a = toon.load(frames / f"f{5 * k:04d}.png")
        m = toon.fit(a, a)
        canvas = toon.to_canvas(a, m)
        back = toon.to_frame(key(canvas), m, (a.shape[1], a.shape[0]))
        # The same trip with the true alpha (no key): what the scaling alone costs.
        truth_trip = toon.to_frame(_alpha_canvas(a, m), m, (a.shape[1], a.shape[0]))
        print(k, report(a, back), "| scaling only:", report(a, truth_trip))


def _alpha_canvas(a: np.ndarray, m: np.ndarray) -> np.ndarray:
    import toon

    pm = cv2.warpAffine(toon.premult(a), m, (toon.W, toon.H), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_CONSTANT)
    if m[0, 0] < 1:
        small = cv2.resize(toon.premult(a), None, fx=m[0, 0], fy=m[1, 1], interpolation=cv2.INTER_AREA)
        shift = np.array([[1, 0, m[0, 2]], [0, 1, m[1, 2]]], np.float64)
        pm = cv2.warpAffine(small, shift, (toon.W, toon.H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    return toon.unpremult(pm)


def partial(alpha: np.ndarray) -> float:
    solid = int((alpha >= 235).sum())
    part = int(((alpha >= 24) & (alpha < 235)).sum())
    return part / max(1, solid + part)


def report(truth: np.ndarray, got: np.ndarray) -> str:
    box = (truth[..., 3] > 0) | (got[..., 3] > 0)
    da = np.abs(truth[..., 3] - got[..., 3])[box].mean()
    both = (truth[..., 3] > 200) & (got[..., 3] > 200)
    dc = np.abs(truth[..., :3] - got[..., :3])[both].mean()
    return (f"alpha MAE {da:.2f}, colour MAE (solid) {dc:.2f}, partial {partial(truth[..., 3]):.3f} -> "
            f"{partial(got[..., 3]):.3f}")


if __name__ == "__main__":
    if sys.argv[1] == "selftest":
        selftest(Path(sys.argv[2]), [int(x) for x in sys.argv[3:]])
