"""Paired LPIPS: per drawing, each held-out set against a base set; mean difference with a 95% bootstrap interval
and how often each is closer. usage: python -I lpips_paired.py <drawings> <base=dir> <label=dir> ..."""
import json
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
import heldout_fix  # noqa: E402
import judge  # noqa: E402


def scores(draw: Path, d: Path) -> np.ndarray:
    out = []
    for path in sorted(d.glob("f*.png")):
        with torch.no_grad():
            out.append(float(heldout_fix.NET(heldout_fix.tensor(judge.load(draw / path.name, 1)),
                                             heldout_fix.tensor(judge.load(path, 1)))))
    return np.array(out)


def main() -> None:
    draw = Path(sys.argv[1])
    base_label, base_dir = sys.argv[2].split("=", 1)
    base = scores(draw, Path(base_dir))
    rng = np.random.default_rng(0)
    for item in sys.argv[3:]:
        label, d = item.split("=", 1)
        s = scores(draw, Path(d))
        diff = s - base
        boots = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(5000)]
        print(json.dumps({"set": label, "vs": base_label, "mean_diff": round(float(diff.mean()), 5),
                          "ci95": [round(float(np.percentile(boots, 2.5)), 5), round(float(np.percentile(boots, 97.5)), 5)],
                          "closer_in": round(float((diff < 0).mean()), 3)}))


if __name__ == "__main__":
    main()
