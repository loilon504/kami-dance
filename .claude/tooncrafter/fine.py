"""Re-time every pair by its own motion, from an interpolator's frames at a fine step (samples_rife.py and the like).

For pair k, with its S - 1 samples at t = j / S between drawings k and k + 1 (the shipped 2x drawings at j = 0, S):
  1. each sample through tools/deghost.py's fix at its own t, as the pipeline would treat it;
  2. the change between every two of them, as tools/smoothness.py measures a step (1x, premultiplied, blurred);
  3. the four in-betweens: --pick minimax keeps the four that make the pair's five steps most even (the smallest
     largest-step-over-mean, searched over every choice of four), --pick arc the four nearest .2 .4 .6 .8 of the
     summed steps, --pick even j = S/5, 2S/5, ... (RIFE's own timing, the shipped one at S = 5k);
  4. each through tools/crisp.py's crisp at its own t.
Writes a whole frame set (drawings hard-linked from the frames dir) and meta.json with every pair's picks.

usage: python -I fine.py <frames 2x dir> <samples dir> <out dir> [--step 60] [--pick minimax|arc|even]
         [--pairs 107,108] [--no-deghost] [--procs 96] [--picks <earlier meta.json>] [--crisp-t pos|actual]
         [--no-fade] [--crisp-pick] [--no-softer] [--slack .03] [--max-amount 1.5]
         [--ease even.meta.json,turns.meta.json] [--ease-kind lin|geo] [--floor .25] [--ease-cap 1.3]
  --picks reuses an earlier run's choices (only the four kept frames are made again). --crisp-t pos sharpens to the
  drawings' sharpness lerped at i/5, as crisp.py and the gate do; actual at the frame's own t.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import shutil
import sys
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")

import cv2
import numpy as np

cv2.setNumThreads(1)

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import crisp  # noqa: E402
import deghost  # noqa: E402
import smoothness  # noqa: E402

COMBOS: dict[int, np.ndarray] = {}
FADE = smoothness.FADE - 0.01  # a little under the gate's line: crisp.py's sharpening moves alpha too


def combos(s: int) -> np.ndarray:
    if s not in COMBOS:
        c = np.array(list(itertools.combinations(range(1, s), 4)), np.int32)
        COMBOS[s] = np.concatenate([np.zeros((len(c), 1), np.int32), c, np.full((len(c), 1), s, np.int32)], 1)
    return COMBOS[s]


def one(im: np.ndarray) -> np.ndarray:
    """2x to 1x as smoothness.py loads a frame (after an 8-bit save)."""
    return cv2.resize(np.rint(np.clip(im, 0, 255)), None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)


def small(im: np.ndarray) -> np.ndarray:
    return smoothness.blurred(cv2.resize(im, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))


def choose(bl: list[np.ndarray], mode: str, ok: np.ndarray | None = None, sharp: np.ndarray | None = None,
           shape: list[float] | None = None, slack: float = 0.03,
           floor_sharp: bool = False, cap: float | None = None) -> tuple[list[int], list[float]]:
    """ok[j]: sample j may be shown (minimax only; all of them when no four are). sharp[j, i]: how crisp sample j
    ends up at position i; of the choices within slack of the most even, the crispest is kept."""
    s = len(bl) - 1
    if mode == "even":
        pick = [round(s * i / 5) for i in range(1, 5)]
    elif mode == "arc":
        adj = [float(np.abs(bl[j] - bl[j + 1]).mean()) for j in range(s)]
        cum = np.concatenate([[0], np.cumsum(adj)]) / max(sum(adj), 1e-9)
        pick, last = [], 0
        for i, target in enumerate((0.2, 0.4, 0.6, 0.8)):
            j = min(range(last + 1, s - (3 - i)), key=lambda j: abs(cum[j] - target))
            pick.append(j)
            last = j
    else:
        flat = np.stack([b.ravel() for b in bl])
        d = np.zeros((s + 1, s + 1), np.float32)
        for a in range(s + 1):
            d[a, a + 1:] = np.abs(flat[a + 1:] - flat[a]).mean(axis=1)
        c = combos(s)
        if ok is not None:
            keep = ok[c[:, 1:5]].all(axis=1)
            if keep.any():
                c = c[keep]
        if sharp is not None and floor_sharp:  # no frame softer than RIFE's own at that position (j = i S / 5)
            even = [round(s * (i + 1) / 5) for i in range(4)]
            keep = np.all([sharp[c[:, i + 1], i] >= sharp[even[i], i] - 0.005 for i in range(4)], axis=0)
            if keep.any():
                c = c[keep]
        steps = d[c[:, :-1], c[:, 1:]]
        if shape is not None:  # eased: each step against its share of the pair's ramp
            if cap:  # but no choice less even, as the gate counts it, than cap
                keep = steps.max(axis=1) / np.maximum(steps.mean(axis=1), 1e-9) <= cap
                if keep.any():
                    c, steps = c[keep], steps[keep]
            steps = steps / np.array(shape, np.float32)
        mean = steps.mean(axis=1)
        score = steps.max(axis=1) / np.maximum(mean, 1e-9)
        best = int(np.argmin(score))
        if sharp is not None:
            near = np.flatnonzero(score <= score[best] * (1 + slack))
            gain = sum(sharp[c[near, i + 1], i] for i in range(4))
            best = int(near[np.argmax(gain)])
        pick = [int(x) for x in c[best, 1:5]]
    full = [0] + pick + [s]
    steps = [float(np.abs(bl[full[i]] - bl[full[i + 1]]).mean()) * 1000 / 255 for i in range(5)]
    return pick, steps


def excess(f: np.ndarray, base: float) -> float:
    a = cv2.resize(f[..., 3], None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    return smoothness.partial(a) - base


def run(job: tuple) -> dict:
    frames, samples, out, n, s, k, mode, dg, given, crisp_t, no_fade, crisp_pick, shape, slack, no_softer, cap = job
    a = deghost.load(frames / f"f{5 * k:04d}.png")
    b = deghost.load(frames / f"f{5 * ((k + 1) % n):04d}.png")
    fs: dict[int, np.ndarray] = {0: a, s: b}
    for j in (given or range(1, s)):
        f = deghost.load(samples / f"p{k:03d}-{j:03d}.png")
        fs[j] = deghost.fix(f, a, b, j / s) if dg else f
    if given:
        pick = given
        steps = [0.0] * 5
    else:
        ok = None
        if no_fade:
            base = max(excess(a, 0), excess(b, 0))
            ok = np.array([j in (0, s) or excess(fs[j], base) <= FADE for j in range(s + 1)])
        sharp = None
        if crisp_pick:  # sharp[j, i]: sample j after crisp.py at position i, at 1x over the drawings' lerp, as the gate
            ta, tb = crisp.tenengrad(a), crisp.tenengrad(b)
            ga, gb = smoothness.tenengrad(one(a)), smoothness.tenengrad(one(b))
            sharp = np.ones((s + 1, 4))
            for j in range(1, s):
                for i in range(4):
                    t = (i + 1) / 5
                    f = crisp.crisp(fs[j], crisp.TARGET * (ta * (1 - t) + tb * t))
                    sharp[j, i] = smoothness.tenengrad(one(f)) / max(ga * (1 - t) + gb * t, 1e-6)
        pick, steps = choose([small(fs[j]) for j in range(s + 1)], mode, ok, sharp, shape, slack, no_softer, cap)
    ta, tb = crisp.tenengrad(a), crisp.tenengrad(b)
    for i, j in enumerate(pick):
        t = j / s if crisp_t == "actual" else (i + 1) / 5
        crisp.save(out / f"f{5 * k + i + 1:04d}.png", crisp.crisp(fs[j], crisp.TARGET * (ta * (1 - t) + tb * t)))
    return {"pair": k, "pick": pick, "steps": [round(x, 2) for x in steps]}


def ease(metas: list[Path], n: int, kind: str = "lin", floor: float = 0.25) -> dict[int, list[float]]:
    """Each pair's five steps as a ramp from the speed at its first drawing to the speed at its second, where the
    speed at a drawing is the geometric mean of the mean steps of the two pairs that meet there: the change of
    speed is spread over the pair instead of falling all at once on the drawing. Floored at FLOOR of the pair's
    mean step (--floor), so no step stops. --ease-kind geo ramps in log speed."""
    mean: dict[int, float] = {}
    for m in metas:
        for r in json.loads(m.read_text()):
            mean[r["pair"]] = max(sum(r["steps"]) / 5, 1e-3)
    at = {k: math.sqrt(mean[(k - 1) % n] * mean[k]) for k in range(n)}
    out = {}
    for k in range(n):
        a, b = at[k], at[(k + 1) % n]
        if kind == "geo":  # the same ratio from step to step: a big change of speed spread evenly in log
            w = [math.exp(math.log(a) + (math.log(b) - math.log(a)) * (i + 0.5) / 5) for i in range(5)]
        else:
            w = [a + (b - a) * (i + 0.5) / 5 for i in range(5)]
        top = sum(w) / 5
        w = [max(x / top, floor) for x in w]
        out[k] = [x / (sum(w) / 5) for x in w]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("frames", type=Path)
    ap.add_argument("samples", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--step", type=int, default=60)
    ap.add_argument("--pick", default="minimax")
    ap.add_argument("--pairs", default=None)
    ap.add_argument("--no-deghost", action="store_true")
    ap.add_argument("--procs", type=int, default=96)
    ap.add_argument("--picks", type=Path, default=None)
    ap.add_argument("--crisp-t", default="pos")
    ap.add_argument("--no-fade", action="store_true", help="keep no frame with more half-clear pixels than a fade")
    ap.add_argument("--crisp-pick", action="store_true", help="of near-even choices, keep the crispest")
    ap.add_argument("--slack", type=float, default=0.03, help="how much less even a crisper choice may be")
    ap.add_argument("--no-softer", action="store_true", help="no frame softer than the evenly timed one at its place")
    ap.add_argument("--max-amount", type=float, default=crisp.MAX_AMOUNT, help="crisp.py's sharpening ceiling")
    ap.add_argument("--ease", default=None, help="meta.json files of an even run (later ones win): ease each pair")
    ap.add_argument("--ease-kind", default="lin", choices=["lin", "geo"])
    ap.add_argument("--floor", type=float, default=0.25)
    ap.add_argument("--ease-cap", type=float, default=None, help="eased, but no pair's gate hitch over this")
    args = ap.parse_args()
    crisp.MAX_AMOUNT = args.max_amount
    given = {r["pair"]: r["pick"] for r in json.loads(args.picks.read_text())} if args.picks else {}
    n = len(list(args.frames.glob("f*.png"))) // 5
    pairs = [int(p) for p in args.pairs.split(",")] if args.pairs else list(range(n))
    if not args.pairs:
        shutil.rmtree(args.out, ignore_errors=True)
    args.out.mkdir(parents=True, exist_ok=True)
    for k in range(n):
        if not (args.out / f"f{5 * k:04d}.png").exists():
            os.link(args.frames / f"f{5 * k:04d}.png", args.out / f"f{5 * k:04d}.png")
    shapes = ease([Path(p) for p in args.ease.split(",")], n, args.ease_kind, args.floor) if args.ease else {}
    jobs = [(args.frames, args.samples, args.out, n, args.step, k, args.pick, not args.no_deghost, given.get(k),
             args.crisp_t, args.no_fade, args.crisp_pick or args.no_softer, shapes.get(k), args.slack, args.no_softer,
             args.ease_cap) for k in pairs]
    with Pool(args.procs) as pool:
        meta = pool.map(run, jobs, chunksize=1)
    (args.out.parent / f"{args.out.name}.meta.json").write_text(json.dumps(meta))
    print(f"{len(meta)} pairs re-timed into {args.out} ({args.pick}, step 1/{args.step})")


if __name__ == "__main__":
    main()
