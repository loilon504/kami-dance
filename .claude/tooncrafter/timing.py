"""Is the hidden drawing at the middle of its neighbours' time? Held-out with RIFE at other times than .5.

The artist eases: drawing j is not always halfway (in motion) between j - 1 and j + 1. A guess of where it falls,
without looking at it: the speeds just outside, v0 = step(j - 2, j - 1) and v1 = step(j + 1, j + 2) (tools/smoothness.py's
step between drawings), taken as a speed changing at a constant rate over j - 2 .. j + 2; then the share of the way
from j - 1 to j + 1 covered at its time middle is t* = (3 a + b) / (4 (a + b)), a and b the speeds at j - 1 and j + 1
(--rule speed). Scores (LPIPS, as heldout_lpips.py) per drawing at every t of the grid, the rule's t (nearest grid
point, or exact with --exact dir), and the oracle (the best grid t, looking at the drawing: a ceiling, not a method).

usage: python -I timing.py <frames 2x dir> <base held dir (t = .5)> <out.json> <t=held dir>... [--exact dir]
       python -I timing.py <frames 2x dir> --write-t <t.json> [--damp 1]   (the rule's t per drawing, for vfi.py)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
sys.path.insert(0, str(here.parents[1] / "tools"))
import deghost  # noqa: E402
import fine  # noqa: E402


def rule(frames: Path, damp: float = 1.0) -> dict[int, float]:
    n = len(list(frames.glob("f*.png"))) // 5
    small = [fine.small(deghost.load(frames / f"f{5 * k:04d}.png")) for k in range(n)]
    step = [float(np.abs(small[k] - small[(k + 1) % n]).mean()) for k in range(n)]  # k -> k + 1
    out = {}
    for j in range(n):
        v0, v1 = step[(j - 2) % n], step[(j + 1) % n]
        a, b = v0 + (v1 - v0) / 6, v0 + 5 * (v1 - v0) / 6
        a, b = max(a, 1e-6), max(b, 1e-6)
        t = (3 * a + b) / (4 * (a + b))
        out[j] = float(np.clip(0.5 + damp * (t - 0.5), 0.3, 0.7))
    return out


def main() -> None:
    frames = Path(sys.argv[1])
    if "--write-t" in sys.argv:
        damp = float(sys.argv[sys.argv.index("--damp") + 1]) if "--damp" in sys.argv else 1.0
        ts = rule(frames, damp)
        Path(sys.argv[sys.argv.index("--write-t") + 1]).write_text(json.dumps(ts))
        print("t* spread:", np.percentile(list(ts.values()), [5, 25, 50, 75, 95]).round(3))
        return
    import heldout_lpips as hl
    import torch
    base, out = Path(sys.argv[2]), Path(sys.argv[3])
    exact = Path(sys.argv[sys.argv.index("--exact") + 1]) if "--exact" in sys.argv else None
    grid = {0.5: base}
    for a in sys.argv[4:]:
        if "=" in a:
            t, d = a.split("=", 1)
            grid[float(t)] = Path(d)
    n = len(list(frames.glob("f*.png"))) // 5
    ts = sorted(grid)
    lp = np.zeros((n, len(ts)))
    ex = np.zeros(n)
    for j in range(n):
        truth = hl.tensor(deghost.load(frames / f"f{5 * j:04d}.png"))
        with torch.no_grad():
            for i, t in enumerate(ts):
                lp[j, i] = float(hl.NET(truth, hl.tensor(deghost.load(grid[t] / f"h{j:04d}.png"))))
            if exact:
                ex[j] = float(hl.NET(truth, hl.tensor(deghost.load(exact / f"h{j:04d}.png"))))
    r = rule(frames)
    near = np.array([lp[j, int(np.argmin([abs(t - r[j]) for t in ts]))] for j in range(n)])
    b = lp[:, ts.index(0.5)]
    rng = np.random.default_rng(0)

    def vs(s: np.ndarray) -> dict:
        d = s - b
        boots = [d[rng.integers(0, n, n)].mean() for _ in range(5000)]
        return {"mean": round(float(s.mean()), 4), "rel": round(float(d.mean() / b.mean()), 4),
                "ci95": [round(float(np.percentile(boots, 2.5)), 4), round(float(np.percentile(boots, 97.5)), 4)],
                "closer_in": round(float((d < 0).mean()), 3)}

    res = {"grid": {str(t): round(float(lp[:, i].mean()), 4) for i, t in enumerate(ts)},
           "rule_nearest": vs(near), "oracle": vs(lp.min(axis=1)),
           "oracle_t": np.percentile([ts[i] for i in lp.argmin(axis=1)], [5, 25, 50, 75, 95]).round(2).tolist(),
           "rule_t_corr_oracle": round(float(np.corrcoef([r[j] for j in range(n)],
                                                         [ts[i] for i in lp.argmin(axis=1)])[0, 1]), 3)}
    if exact:
        res["rule_exact"] = vs(ex)
    out.write_text(json.dumps({"summary": res, "lp": lp.round(4).tolist(), "ts": ts}))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
