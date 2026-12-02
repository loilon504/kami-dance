"""Spacing with ease: when in each pair her in-betweens should fall, so her speed carries through each drawing.

0.10.0 spaces the four in-betweens evenly (t = .2 .4 .6 .8): constant speed within a pair, a jump in speed at every
drawing (into a jump's apex she rises fast and stops dead). An animator eases instead. Here her body's place in each
drawing (silhouette centre and head top, px at 1x) is a key of a Catmull-Rom spline; each pair's progress s(u) is the
cubic Hermite with the spline's tangent at each end, projected on the pair's own move and kept monotonic
(Fritsch-Carlson), so speed is continuous across drawings. The in-between at u = i/5 is drawn at t = s(u).
A pair that hardly moves keeps even spacing.

usage: python -I ease.py <drawings dir: f0000.png .. at 2x> <out.json>   writes {pair: [t1, t2, t3, t4]}
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

STILL = 1.5  # px at 1x: a pair moving less keeps t = .2 .4 .6 .8


def place(path: Path) -> np.ndarray:
    a = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)[..., 3].astype(np.float32)
    scale = 168 / a.shape[1]
    ys, xs = np.mgrid[0 : a.shape[0], 0 : a.shape[1]]
    total = a.sum()
    rows = np.where((a > 128).sum(axis=1) >= 3)[0]
    return np.array([(xs * a).sum() / total, (ys * a).sum() / total, rows.min()]) * scale


def hermite(u: float, m0: float, m1: float) -> float:
    return (u**3 - 2 * u**2 + u) * m0 + (-2 * u**3 + 3 * u**2) + (u**3 - u**2) * m1


def main() -> None:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    files = sorted(src.glob("f*.png"))
    n = len(files)
    P = np.array([place(f) for f in files])
    times = {}
    for k in range(n):
        p0, p1 = P[k], P[(k + 1) % n]
        d = p1 - p0
        length = float(np.linalg.norm(d))
        if length < STILL:
            times[k] = [0.2, 0.4, 0.6, 0.8]
            continue
        tan0 = (p1 - P[(k - 1) % n]) / 2
        tan1 = (P[(k + 2) % n] - p0) / 2
        m0 = float(np.dot(tan0, d)) / length**2
        m1 = float(np.dot(tan1, d)) / length**2
        m0, m1 = max(0.0, m0), max(0.0, m1)
        # Fritsch-Carlson: keep s monotonic (no stepping back)
        r = m0 * m0 + m1 * m1
        if r > 9:
            m0, m1 = 3 * m0 / r**0.5, 3 * m1 / r**0.5
        times[k] = [round(hermite(i / 5, m0, m1), 4) for i in range(1, 5)]
    Path(out).write_text(json.dumps(times))
    dev = [max(abs(t - (i + 1) / 5) for i, t in enumerate(ts)) for ts in times.values()]
    print(json.dumps({"pairs": n, "eased>0.05": sum(x > 0.05 for x in dev), "eased>0.1": sum(x > 0.1 for x in dev),
                      "max_dev": round(max(dev), 3)}))


if __name__ == "__main__":
    main()
