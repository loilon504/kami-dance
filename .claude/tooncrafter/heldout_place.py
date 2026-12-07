"""Held-out test of where the re-timer puts a frame: hide drawing j, make the span j - 1 .. j + 1 one pair of 10 frames,
and ask where on it the frame at its time middle (frame 5, drawing j's place) falls by each placing rule:

  t.5      RIFE's time .5 (what interpolators do; the held-out baseline)
  arc      half of the span's path (fine.py and retime_drawings.py's even steps: equal change per frame)
  ramp<c>  the share of the path covered at the time middle when the speed eases, in log speed, from the speed before
           the span to the speed after it (retime_drawings.py --ramp: boundary speeds the geometric means of the
           neighbours' and the span's), flattened to hitch <= c
  learn<c> timing_learn.py's held-out t (--learned, from folds that never saw drawing j), as a share of the span's
           path, held to what even steps of hitch <= c allow (the middle frame within c/2 of the way from either end)

Path along the span: fine.small steps between RIFE 4.6 at t = 0, .10, .15, .. .90, 1 (timing.py's grid, held/tgrid-*);
the neighbours' (pairs j - 2 and j + 1, which do not touch drawing j): fine.small steps along a re-timed set's 6 frames
(--set, 5 frames a pair). Each rule's path share is turned into RIFE's t by the span's path; writes one t.json per rule
for `vfi.py rife4.6 ... heldout --t-json`. Drawing j is never read.

usage: python -I heldout_place.py <frames 2x dir> <held dir> <out dir> --set cand-O [--caps 1.15,1.3,10]
         [--learned t-cv.json]
"""
from __future__ import annotations

import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
sys.path.insert(0, str(here.parents[1] / "tools"))
import deghost  # noqa: E402
import fine  # noqa: E402
import retime_drawings as rd  # noqa: E402

TS = [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]


def span(job: tuple) -> tuple[int, list[float]]:
    """Cumulative path at t = 0, TS..., 1 between drawings j - 1 and j + 1 (never drawing j)."""
    frames, held, n, j = job
    ims = [fine.small(deghost.load(frames / f"f{5 * ((j - 1) % n):04d}.png"))]
    ims += [fine.small(deghost.load(held / f"tgrid-{t:.2f}" / f"h{j:04d}.png")) for t in TS]
    ims.append(fine.small(deghost.load(frames / f"f{5 * ((j + 1) % n):04d}.png")))
    steps = [float(np.abs(ims[i + 1] - ims[i]).mean()) for i in range(len(ims) - 1)]
    return j, np.concatenate([[0.0], np.cumsum(steps)]).tolist()


def pair_path(job: tuple) -> tuple[int, float]:
    """Path of pair k along a re-timed set's 6 frames."""
    cand, n, k = job
    ims = [fine.small(deghost.load(cand / f"f{(5 * k + i) % (5 * n):04d}.png")) for i in range(6)]
    return k, float(sum(np.abs(ims[i + 1] - ims[i]).mean() for i in range(5)))


def share(v0: float, v: float, v1: float, cap: float) -> float:
    """Share of the span's path covered at its time middle when speed eases from v0's side to v1's."""
    a, b = np.sqrt(max(v0, 1e-3 * v) * v) / v, np.sqrt(v * max(v1, 1e-3 * v)) / v
    r = rd.ramp(a, b, 200, cap)
    return float(r[:100].sum() / r.sum())


def main() -> None:
    frames, held, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    cand = Path(sys.argv[sys.argv.index("--set") + 1])
    caps = [float(c) for c in (sys.argv[sys.argv.index("--caps") + 1] if "--caps" in sys.argv
                               else "1.15,1.3,10").split(",")]
    n = len(list(frames.glob("f*.png"))) // 5
    with Pool(32) as pool:
        cum = dict(pool.map(span, [(frames, held, n, j) for j in range(n)], chunksize=4))
        path = dict(pool.map(pair_path, [(cand, n, k) for k in range(n)], chunksize=4))
    grid = np.array([0.0, *TS, 1.0])
    learned = ({int(k): v for k, v in json.loads(Path(sys.argv[sys.argv.index("--learned") + 1]).read_text()).items()}
               if "--learned" in sys.argv else None)
    rules: dict[str, dict[int, float]] = {"arc": {}, **{f"ramp{c:g}": {} for c in caps}}
    if learned:
        rules.update({f"learn{c:g}": {} for c in caps})
    for j in range(n):
        c = np.array(cum[j])
        S = c[-1]
        frac = {"arc": 0.5}
        v0, v1, v = path[(j - 2) % n] / 5, path[(j + 1) % n] / 5, S / 10
        for cap in caps:
            frac[f"ramp{cap:g}"] = share(v0, v, v1, cap)
            if learned:
                f = float(np.interp(learned[j], grid, c)) / S  # the learned t's share of the path
                frac[f"learn{cap:g}"] = float(np.clip(f, 1 - cap / 2, cap / 2))
        for name, f in frac.items():
            rules[name][j] = float(np.clip(np.interp(f * S, c, grid), 0.05, 0.95))
    out.mkdir(parents=True, exist_ok=True)
    for name, ts in rules.items():
        (out / f"t-{name}.json").write_text(json.dumps(ts))
        print(name, "t spread", np.percentile(list(ts.values()), [5, 25, 50, 75, 95]).round(3).tolist())


if __name__ == "__main__":
    main()
