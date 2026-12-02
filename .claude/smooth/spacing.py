"""An animator's spacing chart: where her body is in each 60 fps frame, over a stretch of the dance.

For each frame: the centre of her silhouette (alpha-weighted) and the top of her head (first row with 3+ solid
pixels), in px at 1x. Smooth motion draws a smooth curve; a hold then a snap draws a staircase. One line per set.

usage: python -I spacing.py <out.png> <from drawing> <to drawing> <label=dir> ...
"""
import sys
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402


def measure(path: Path) -> tuple[float, float, float]:
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    a = im[..., 3].astype(np.float32)
    scale = 168 / im.shape[1]
    ys, xs = np.mgrid[0 : a.shape[0], 0 : a.shape[1]]
    total = a.sum()
    cx, cy = (xs * a).sum() / total, (ys * a).sum() / total
    rows = np.where((a > 128).sum(axis=1) >= 3)[0]
    top = rows.min() if len(rows) else 0
    return cx * scale, cy * scale, top * scale


def main() -> None:
    out, lo, hi, *sets = sys.argv[1:]
    lo, hi = int(lo), int(hi)
    fig, axes = plt.subplots(3, 1, figsize=(14, 9), sharex=True)
    names = ["centre x (px)", "centre y (px)", "head top y (px)"]
    for item in sets:
        label, d = item.split("=", 1)
        js = list(range(5 * lo, 5 * hi + 1))
        vals = np.array([measure(Path(d) / f"f{j % 2090:04d}.png") for j in js])
        t = np.array(js) / 60
        for i, ax in enumerate(axes):
            ax.plot(t, vals[:, i], marker="o", markersize=2.5, linewidth=1, label=label)
    for i, ax in enumerate(axes):
        ax.set_ylabel(names[i])
        ax.grid(alpha=0.3)
        for k in range(lo, hi + 1):
            ax.axvline(5 * k / 60, color="grey", alpha=0.15, linewidth=0.6)
    axes[1].invert_yaxis()
    axes[2].invert_yaxis()
    axes[0].legend()
    axes[-1].set_xlabel(f"seconds (drawings {lo}..{hi}; grey lines: the artist's drawings, 12 a second)")
    fig.tight_layout()
    fig.savefig(out, dpi=110)


if __name__ == "__main__":
    main()
