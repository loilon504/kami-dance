"""Held-out LPIPS: each guess of a hidden drawing j against the artist's drawing j, as the 0.11.0 judge scored it
(AlexNet LPIPS on a grey ground, 2x, lower is closer). Prints per drawing and a paired summary (mean difference with a
95% bootstrap interval, and how often the second set is closer).

usage: python -I heldout_lpips.py <frames 2x dir> --drawings 107,108 <label=pattern>...
  pattern: a path with {j} for the drawing, several joined with '+' are averaged (e.g. dir/h{j:04d}-7.png+dir/...)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import lpips
import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import deghost  # noqa: E402

torch.set_num_threads(8)
NET = lpips.LPIPS(net="alex", verbose=False)


def tensor(im: np.ndarray) -> torch.Tensor:
    rgb = deghost.on_grey(im) / 127.5 - 1
    return torch.from_numpy(rgb.transpose(2, 0, 1)[None].astype(np.float32))


def main() -> None:
    frames = Path(sys.argv[1])
    js = [int(x) for x in sys.argv[sys.argv.index("--drawings") + 1].split(",")]
    sets = [a.split("=", 1) for a in sys.argv[sys.argv.index("--drawings") + 2:]]
    table = {label: [] for label, _ in sets}
    for j in js:
        truth = tensor(deghost.load(frames / f"f{5 * j:04d}.png"))
        row = []
        for label, pattern in sets:
            vals = []
            for p in pattern.split("+"):
                with torch.no_grad():
                    vals.append(float(NET(truth, tensor(deghost.load(Path(p.format(j=j)))))))
            table[label].append(float(np.mean(vals)))
            row.append(f"{label} {np.mean(vals):.4f}")
        print(j, "  ".join(row))
    base_label = sets[0][0]
    base = np.array(table[base_label])
    rng = np.random.default_rng(0)
    for label, _ in sets:
        s = np.array(table[label])
        diff = s - base
        boots = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(5000)]
        print(json.dumps({"set": label, "mean": round(float(s.mean()), 4), "vs": base_label,
                          "mean_diff": round(float(diff.mean()), 4),
                          "ci95": [round(float(np.percentile(boots, 2.5)), 4), round(float(np.percentile(boots, 97.5)), 4)],
                          "closer_in": round(float((diff < 0).mean()), 3)}))


if __name__ == "__main__":
    main()
