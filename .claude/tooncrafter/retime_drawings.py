"""Move the drawings themselves a frame or two, so her speed carries over from one pair to the next.

Every pair now has five frames however far it moves, so a pair that barely moves next to one that moves ten times as
far changes speed tenfold at the drawing between them. Here drawing k is shown at frame 5k + o_k, |o_k| <= --shift
(o_0 = 0, the loop's length kept), so pair k has L_k = 5 + o_{k+1} - o_k frames, --min-frames <= L_k <= --max-frames.
Its speed is its path P_k (the gate's step summed along a re-timed set's five frames, --path) over L_k. The offsets
minimise, by dynamic programming over the loop, the squared change of log speed between pairs that both move, plus
--stay times o_k squared.

Then every pair's L_k - 1 in-betweens are picked from its samples at t = j/60 (RIFE 4.6 deghosted at its own t, or a
turn's dense ToonCrafter + RIFE samples, seeds.json), every other one past 5 frames: as fine.py, the choice with the
smallest gate hitch among samples under the fade line, and of those within --slack of it, the crispest as the gate
measures each at its place; each crisped at the drawings' lerp at its place i / L_k (crisp.py).

usage: python -I retime_drawings.py <frames 2x dir> <rife samples> <out dir> --path frames-cand-O.json
         [--turns seeds-dense/seeds.json] [--shift 2] [--min-frames 3] [--max-frames 8] [--stay .01] [--slack .03]
         [--procs 96] [--hitch-cap 1.2] [--max-amount 1.5] [--turn-cut] [--slack-abs 1.1]
         [--turn-min-frames 7] [--ramp 1.15 [--ramp-still]] [--times cand-V2.times.json]
  writes <out>/f*.png (2090 frames), <out>.times.json (each drawing's frame), <out>.meta.json
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import shutil
import sys
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")

import cv2  # noqa: E402
import numpy as np  # noqa: E402

cv2.setNumThreads(1)
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
sys.path.insert(0, str(here.parents[1] / "tools"))
import crisp  # noqa: E402
import deghost  # noqa: E402
import fine  # noqa: E402
import smoothness  # noqa: E402

MOVES = 1.0  # mean gate step below which a pair counts as still
RAMP_SOFT = 1.0  # --ramp-soft: a ramped choice's crispness (summed over its frames) may be this much under the even one's
STALL = 0.0  # --turn-stall: a turn's smallest step at least this times its mean step (no stall then lurch)
CUT_CAP = 1.25  # --turn-hitch: a turn's least-cut choice keeps the gate's hitch under this
RAMP_HITCH = 1.15  # --ramp-hitch: a ramped choice keeps the gate's hitch under this (or the pair's best)
SLACK_ABS = 0.0  # --slack-abs: a crisper choice may always be this even (hitch), whatever the best


def plan(path: np.ndarray, shift: int, lmin: int, lmax: int, stay: float,
         allowed: dict[int, set[int]] | None = None) -> list[int]:
    """Offsets o_0..o_{n-1} (o_0 = 0) minimising speed changes between moving pairs; allowed[k]: pair k's lengths."""
    allowed = allowed or {}

    def fits(k: int, L: int) -> bool:
        return lmin <= L <= lmax and L in allowed.get(k, range(lmin, lmax + 1))

    n = len(path)
    offs = list(range(-shift, shift + 1))
    moving = path / 5 >= MOVES

    def boundary(k: int, l0: int, l1: int) -> float:  # between pair k (l0 frames) and pair k + 1 (l1 frames)
        k1 = (k + 1) % n
        if not (moving[k] and moving[k1]):
            return 0.0
        return float((np.log(path[k] / l0) - np.log(path[k1] / l1)) ** 2)

    best_total, best_offs = np.inf, None
    for o1 in offs:  # pair 0 = (o_0 = 0, o_1)
        l0 = 5 + o1
        if not fits(0, l0):
            continue
        # state after pair k: (o_k, o_{k+1}); cost so far
        cost = {(0, o1): stay * o1 * o1}
        back: list[dict] = [{}]
        for k in range(1, n):
            new, bk = {}, {}
            for (a, b), c in cost.items():
                lprev = 5 + b - a
                for o in (offs if k < n - 1 else [0]):  # o_{k+1}; o_n = o_0 = 0
                    lk = 5 + o - b
                    if not fits(k, lk):
                        continue
                    v = c + boundary(k - 1, lprev, lk) + (stay * o * o if k < n - 1 else 0)
                    if v < new.get((b, o), np.inf):
                        new[(b, o)], bk[(b, o)] = v, (a, b)
            cost = new
            back.append(bk)
        for (a, b), c in cost.items():  # b = o_n = 0; close the loop: pair n-1 -> pair 0
            v = c + boundary(n - 1, 5 + b - a, l0)
            if v < best_total:
                offs_k, st = [0] * n, (a, b)
                for k in range(n - 1, 0, -1):  # st = (o_k, o_{k+1})
                    offs_k[k] = st[0]
                    st = back[k][st]
                best_total, best_offs = v, offs_k
    return best_offs


COMBOS: dict[tuple[int, int], np.ndarray] = {}


def dis_cuts(fs: dict[int, np.ndarray], nodes: list[int]) -> np.ndarray:
    """cut[i, j]: the change from sample i to j that DIS flow (deghost.py's) does not explain, at 1x on grey."""
    s = max(fs)
    g = {j: cv2.resize(deghost.on_grey(fs[j]), None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
         for j in [0, *nodes, s]}
    h, w = g[0].shape[:2]
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    cut = np.zeros((s + 1, s + 1), np.float32)
    keys = sorted(g)
    for x, i in enumerate(keys):
        for j in keys[x + 1:]:
            flow = deghost.DIS.calc(deghost.grey8(g[i]), deghost.grey8(g[j]), None)
            back = cv2.remap(g[j], gx + flow[..., 0], gy + flow[..., 1], cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_REPLICATE)
            cut[i, j] = float(np.abs(back - g[i]).mean())
    return cut


def ramp(a: float, b: float, L: int, cap: float) -> np.ndarray:
    """Relative step sizes (mean 1) for a pair of L frames whose speed runs from a to b times its mean, in log speed,
    flattened until the largest is at most cap times the mean (the gate's hitch)."""
    x = (np.arange(L) + 0.5) / L
    g = (1 - x) * np.log(a) + x * np.log(b)
    lo, hi = 0.0, 1.0
    for _ in range(30):
        mid = (lo + hi) / 2
        r = np.exp(mid * g)
        lo, hi = (mid, hi) if r.max() / r.mean() <= cap else (lo, mid)
    r = np.exp(lo * g)
    return r / r.mean()


def chain(d: np.ndarray, nodes: list[int], ok: np.ndarray, sharp: dict[int, np.ndarray], m: int,
          slack: float, cut: np.ndarray | None = None, cut_cap: float | None = None,
          target: np.ndarray | None = None) -> list[int]:
    """m in-betweens from `nodes` (ok ones): as fine.py, the choice with the smallest largest step over the mean
    step (the gate's hitch), searched over every choice, and of those within slack of it, the crispest where each
    frame actually sits (sharp[j][i - 1]: sample j at in-between i)."""
    s = len(d) - 1
    use = [j for j in nodes if ok[j]]
    if len(use) < m:
        use = nodes
    key = (len(use), m)
    if key not in COMBOS:
        COMBOS[key] = np.array(list(itertools.combinations(range(len(use)), m)), np.int32)
    idx = COMBOS[key]
    c = np.concatenate([np.zeros((len(idx), 1), np.int32), np.array(use, np.int32)[idx],
                        np.full((len(idx), 1), s, np.int32)], axis=1)
    steps = d[c[:, :-1], c[:, 1:]]
    score = steps.max(axis=1) / np.maximum(steps.mean(axis=1), 1e-9)
    if cut is not None:  # a turn: of the choices even enough for the gate, the smallest largest unexplained change
        even = score <= max(score.min() * (1 + slack), cut_cap or CUT_CAP)
        steady = steps.min(axis=1) / np.maximum(steps.mean(axis=1), 1e-9) >= STALL  # no step much under the mean
        even = even & steady if (even & steady).any() else even
        worst = np.where(even, cut[c[:, :-1], c[:, 1:]].max(axis=1), np.inf)
        near = np.flatnonzero(worst <= worst.min() * (1 + slack))
    elif target is not None:  # --ramp: steps shaped like target (relative), so speed carries across the drawings
        off = np.abs(np.log(np.maximum(steps, 1e-9) / np.maximum(steps.mean(axis=1, keepdims=True), 1e-9) / target))
        every = sum(np.array([sharp[j][i] for j in c[:, i + 1]]) for i in range(m))
        flat = np.flatnonzero(score <= max(score.min() * (1 + slack), SLACK_ABS))
        floor = every[flat].max() - RAMP_SOFT  # no softer than the even pick
        fit = (score <= max(score.min() * (1 + slack), RAMP_HITCH)) & (every >= floor)
        miss = np.where(fit, off.max(axis=1), np.inf)
        near = np.flatnonzero(miss <= miss.min() + slack)
    else:
        near = np.flatnonzero(score <= max(score.min() * (1 + slack), SLACK_ABS))
    gain = sum(np.array([sharp[j][i] for j in c[near, i + 1]]) for i in range(m))
    return [int(x) for x in c[near[int(np.argmax(gain))], 1:-1]]


def samples(frames: Path, rife: Path, turn_samples: str | None, n: int, k: int):
    s = 60
    a = deghost.load(frames / f"f{5 * k:04d}.png")
    b = deghost.load(frames / f"f{5 * ((k + 1) % n):04d}.png")
    turn = turn_samples is not None
    src = Path(turn_samples) if turn else rife
    fs = {0: a, s: b}
    for j in range(1, s):
        f = deghost.load(src / f"p{k:03d}-{j:03d}.png")
        fs[j] = f if turn else deghost.fix(f, a, b, j / s)
    base = max(fine.excess(a, 0), fine.excess(b, 0))
    ok = np.array([j in (0, s) or fine.excess(fs[j], base) <= fine.FADE for j in range(s + 1)])
    bl = [fine.small(fs[j]) for j in range(s + 1)]
    flat = np.stack([x.ravel() for x in bl])
    d = np.zeros((s + 1, s + 1), np.float32)
    for i in range(s + 1):
        d[i, i + 1:] = np.abs(flat[i + 1:] - flat[i]).mean(axis=1)
    return a, b, fs, ok, d


def nodes_for(L: int, s: int = 60) -> list[int]:
    return list(range(1, s)) if L <= 5 else list(range(2, s, 2))  # every other sample past 5 frames


def feasible(job: tuple) -> tuple[int, dict[int, float]]:
    """The smallest gate hitch pair k can have with L frames, for each L."""
    frames, rife, turn_samples, n, k, lmin, lmax = job
    _, _, _, ok, d = samples(frames, rife, turn_samples, n, k)
    out = {}
    for L in range(lmin, lmax + 1):
        nodes = nodes_for(L)
        use = [j for j in nodes if ok[j]]
        use = use if len(use) >= L - 1 else nodes
        key = (len(use), L - 1)
        if key not in COMBOS:
            COMBOS[key] = np.array(list(itertools.combinations(range(len(use)), L - 1)), np.int32)
        idx = COMBOS[key]
        c = np.concatenate([np.zeros((len(idx), 1), np.int32), np.array(use, np.int32)[idx],
                            np.full((len(idx), 1), 60, np.int32)], axis=1)
        steps = d[c[:, :-1], c[:, 1:]]
        out[L] = float((steps.max(axis=1) / np.maximum(steps.mean(axis=1), 1e-9)).min())
    return k, out


def run(job: tuple) -> dict:
    frames, rife, turn_samples, out, n, k, t0, L, slack, turn_cut, target = job
    s = 60
    a, b, fs, ok, d = samples(frames, rife, turn_samples, n, k)
    ta, tb = crisp.tenengrad(a), crisp.tenengrad(b)
    ga, gb = smoothness.tenengrad(fine.one(a)), smoothness.tenengrad(fine.one(b))
    nodes = nodes_for(L)
    sharp = {}
    for j in nodes:
        if not ok[j]:
            continue
        sharp[j] = np.ones(L - 1)
        for i in range(1, L):
            t = i / L
            f = crisp.crisp(fs[j], crisp.TARGET * (ta * (1 - t) + tb * t))
            sharp[j][i - 1] = smoothness.tenengrad(fine.one(f)) / max(ga * (1 - t) + gb * t, 1e-6)
    for j in nodes:
        sharp.setdefault(j, np.zeros(L - 1))
    cut = dis_cuts(fs, nodes) if (turn_cut and turn_samples is not None) else None
    picks = chain(d, nodes, ok, sharp, L - 1, slack, cut, target=None if cut is not None else target)
    for i, j in enumerate(picks, 1):
        t = i / L
        crisp.save(out / f"f{t0 + i:04d}.png", crisp.crisp(fs[j], crisp.TARGET * (ta * (1 - t) + tb * t)))
    full = [0] + picks + [s]
    steps = [float(d[full[i], full[i + 1]]) * 1000 / 255 for i in range(L)]
    full_cut = [float(cut[full[i], full[i + 1]]) for i in range(L)] if cut is not None else None
    return {"pair": k, "frames": L, "pick": picks, "steps": [round(x, 2) for x in steps],
            "sharp": [round(float(sharp[j][i - 1]), 3) for i, j in enumerate(picks, 1)],
            "dis_cut": round(max(full_cut), 3) if full_cut else None}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("frames", type=Path)
    ap.add_argument("rife", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--path", type=Path, required=True, help="judge_frames.py json of a 5-frame re-timed set")
    ap.add_argument("--turns", type=Path, default=None, help="seeds.json: turn pair -> dense samples label")
    ap.add_argument("--shift", type=int, default=2)
    ap.add_argument("--min-frames", type=int, default=3)
    ap.add_argument("--max-frames", type=int, default=8)
    ap.add_argument("--stay", type=float, default=0.01)
    ap.add_argument("--slack", type=float, default=0.03)
    ap.add_argument("--procs", type=int, default=96)
    ap.add_argument("--slack-abs", type=float, default=0.0, help="a crisper choice may always have this hitch")
    ap.add_argument("--ramp", type=float, default=0.0, help="shape each pair's steps toward its neighbours' "
                    "speeds, at most this hitch (0: even)")
    ap.add_argument("--ramp-hitch", type=float, default=1.15, help="--ramp keeps each pair's hitch under this")
    ap.add_argument("--ramp-soft", type=float, default=1.0, help="--ramp's choice may be this much softer (summed "
                    "crispness) than the even choice; 0: no softer")
    ap.add_argument("--ramp-still", action="store_true", help="--ramp eases into still pairs too")
    ap.add_argument("--times", type=Path, default=None, help="use these drawing frames instead of planning them")
    ap.add_argument("--turn-min-frames", type=int, default=0, help="turns get at least this many frames")
    ap.add_argument("--turn-cut", action="store_true", help="turns: least unexplained change (DIS) within hitch 1.25")
    ap.add_argument("--max-amount", type=float, default=crisp.MAX_AMOUNT, help="crisp.py's sharpening ceiling")
    ap.add_argument("--hitch-cap", type=float, default=1.2, help="a length is allowed if its best hitch is under this "
                    "or under the pair's best at 5 frames (+.02)")
    args = ap.parse_args()
    crisp.MAX_AMOUNT = args.max_amount  # forked workers inherit it
    global SLACK_ABS, RAMP_HITCH, RAMP_SOFT
    SLACK_ABS, RAMP_HITCH, RAMP_SOFT = args.slack_abs, args.ramp_hitch, args.ramp_soft
    n = len(list(args.frames.glob("f*.png"))) // 5
    total = 5 * n
    gate = np.array(json.loads(args.path.read_text())["gate"])
    path = np.array([gate[5 * k:5 * k + 5].sum() for k in range(n)])
    turns = {}
    if args.turns:
        choice = json.loads(args.turns.read_text())["choice"]
        turns = {int(k): str(args.rife.parent / f"dense-{v}") for k, v in choice.items()}
    best = {k: {} for k in range(n)}
    with Pool(args.procs) as pool:
        best = best if args.times else dict(pool.map(feasible, [(args.frames, args.rife, turns.get(k), n, k, args.min_frames,
                                         args.max_frames) for k in range(n)], chunksize=1))
    # a pair may take L frames only if that keeps it about as even as it could be with 5
    allowed = {k: {L for L, h in best[k].items() if L == 5 or h <= max(best[k][5], args.hitch_cap) + 0.02}
               for k in range(n)} if not args.times else {}
    for k in (turns if not args.times else []):  # --turn-min-frames: spread each turn over more frames (slower)
        longer = {L for L in allowed[k] if L >= args.turn_min_frames}
        allowed[k] = longer or set(range(args.turn_min_frames, args.max_frames + 1))
    if args.times:
        times = json.loads(args.times.read_text())
        offs = [times[k] - 5 * k for k in range(n)]
    else:
        offs = plan(path, args.shift, args.min_frames, args.max_frames, args.stay, allowed)
        times = [5 * k + offs[k] for k in range(n)]
    lengths = [(times[(k + 1) % n] + (total if k == n - 1 else 0)) - times[k] for k in range(n)]
    assert sum(lengths) == total and min(lengths) >= args.min_frames, (sum(lengths), min(lengths))
    shutil.rmtree(args.out, ignore_errors=True)
    args.out.mkdir(parents=True)
    for k in range(n):
        os.link(args.frames / f"f{5 * k:04d}.png", args.out / f"f{times[k]:04d}.png")
    targets = {}
    if args.ramp:  # each moving pair's speed eases toward its moving neighbours' at the drawings between them
        v = path / np.array(lengths)
        for k in range(n):
            if v[k] < MOVES:
                continue
            vp = v[(k - 1) % n] if v[(k - 1) % n] >= MOVES or args.ramp_still else v[k]
            vn = v[(k + 1) % n] if v[(k + 1) % n] >= MOVES or args.ramp_still else v[k]
            vp, vn = max(vp, 0.05 * v[k]), max(vn, 0.05 * v[k])
            targets[k] = ramp(np.sqrt(vp * v[k]) / v[k], np.sqrt(v[k] * vn) / v[k], lengths[k], args.ramp)
    jobs = [(args.frames, args.rife, turns.get(k), args.out, n, k, times[k], lengths[k], args.slack, args.turn_cut,
             targets.get(k)) for k in range(n)]
    with Pool(args.procs) as pool:
        meta = pool.map(run, jobs, chunksize=1)
    (args.out.parent / f"{args.out.name}.times.json").write_text(json.dumps(times))
    (args.out.parent / f"{args.out.name}.meta.json").write_text(json.dumps(meta))
    (args.out.parent / f"{args.out.name}.feasible.json").write_text(json.dumps(best))
    moved = sum(o != 0 for o in offs)
    print(f"{n} drawings, {moved} moved (shift <= {args.shift}); frames per pair "
          f"{np.bincount(lengths).tolist()}; {len(list(args.out.glob('f*.png')))} frames in {args.out}")


if __name__ == "__main__":
    main()
