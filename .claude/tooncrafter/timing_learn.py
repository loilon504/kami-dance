"""Learn when a hidden drawing falls, from its neighbours only, and score it held-out by block cross-validation.

For hidden drawing j, RIFE 4.6 between drawings j - 1 and j + 1 at every grid time t (timing.py's grid dirs). Features
(never drawing j): log steps between neighbouring drawings j-4..j-1 and j+1..j+4 (tools/smoothness.py's step), the step
j-1 -> j+1, and for each grid t how much nearer RIFE's guess is to j - 1 than to j + 1. Ridge regression, one per grid t,
predicts that t's LPIPS gain over t = .5; the t with the best predicted gain is kept. Fitted on K - 1 contiguous blocks
of drawings (minus MARGIN drawings next to the held block), scored on the held block, over all K blocks.

usage: python -I timing_learn.py <frames 2x dir> <timing.json from timing.py> [--k 4,6,8] [--ridge .3,1,3,10]
         [--write <t.json>]   (fit on every drawing, write the chosen t per drawing: for a look, not a score)
         [--write-cv <t.json>]  (the held-out choice per drawing, from the fold that did not see it: first k, ridge)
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

MARGIN = 3


def features(frames: Path, ts: list[float]) -> np.ndarray:
    n = len(list(frames.glob("f*.png"))) // 5
    small = [fine.small(deghost.load(frames / f"f{5 * k:04d}.png")) for k in range(n)]

    def st(a: int, b: int) -> float:
        return float(np.abs(small[a % n] - small[b % n]).mean())

    held = frames.parent / "held"
    rows = []
    for j in range(n):
        v = [st(j + o, j + o + 1) for o in (-4, -3, -2, 1, 2, 3)]
        gap = []
        for t in ts:
            g = fine.small(deghost.load(held / f"tgrid-{t:.2f}" / f"h{j:04d}.png"))
            gap.append(float(np.abs(g - small[(j - 1) % n]).mean()) - float(np.abs(g - small[(j + 1) % n]).mean()))
        rows.append([1.0, *np.log(np.array(v) + 1e-3), np.log(st(j - 1, j + 1) + 1e-3), *gap])
    return np.array(rows)


def fit_pick(X: np.ndarray, gain: np.ndarray, train: np.ndarray, test: np.ndarray, lam: float) -> np.ndarray:
    A = X[train]
    W = np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ gain[train])  # one column per grid t
    return (X[test] @ W).argmin(axis=1)


def main() -> None:
    frames, timing = Path(sys.argv[1]), Path(sys.argv[2])
    d = json.loads(timing.read_text())
    lp, ts = np.array(d["lp"]), [float(t) for t in d["ts"]]
    n = len(lp)
    b = lp[:, ts.index(0.5)]
    gain = lp - b[:, None]
    X = features(frames, ts)
    ks = [int(x) for x in (sys.argv[sys.argv.index("--k") + 1] if "--k" in sys.argv else "4").split(",")]
    lams = [float(x) for x in (sys.argv[sys.argv.index("--ridge") + 1] if "--ridge" in sys.argv else "1").split(",")]
    rng = np.random.default_rng(0)
    cv = {}
    for k in ks:
        for lam in lams:
            out, chosen = np.zeros(n), np.zeros(n)
            for f in range(k):
                lo, hi = round(n * f / k), round(n * (f + 1) / k)
                test = np.arange(lo, hi)
                train = np.array([j for j in range(n) if not (lo - MARGIN <= j < hi + MARGIN)])
                pick = fit_pick(X, gain, train, test, lam)
                out[test], chosen[test] = lp[test, pick], [ts[i] for i in pick]
            if not cv:
                cv = {j: float(chosen[j]) for j in range(n)}
            diff = out - b
            boots = [diff[rng.integers(0, n, n)].mean() for _ in range(5000)]
            print(json.dumps({"k": k, "ridge": lam, "mean": round(float(out.mean()), 4),
                              "rel": round(float(diff.mean() / b.mean()), 4),
                              "ci95": np.percentile(boots, [2.5, 97.5]).round(4).tolist(),
                              "closer_in": round(float((diff < 0).mean()), 3),
                              "t_at_.5": round(float((chosen == 0.5).mean()), 3)}))
    if "--write-cv" in sys.argv:
        Path(sys.argv[sys.argv.index("--write-cv") + 1]).write_text(json.dumps(cv))
    if "--write" in sys.argv:
        pick = fit_pick(X, gain, np.arange(n), np.arange(n), lams[0])
        Path(sys.argv[sys.argv.index("--write") + 1]).write_text(json.dumps({j: ts[i] for j, i in enumerate(pick)}))


if __name__ == "__main__":
    main()
