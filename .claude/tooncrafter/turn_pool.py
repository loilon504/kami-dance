"""A turn's in-betweens from several ToonCrafter seeds at once, switching seed only where the switch is cheap.

turn_seeds.py keeps one seed a turn. Here the K best seeds of each turn (turn_seeds.py's table: least DIS cut among
the ok ones) pool their dense samples (every other one past 5 frames, under the fade line), and the L - 1 in-betweens
may come from any of them, in time order. The change between any two samples that DIS flow does not explain (the
same cut as retime_drawings.dis_cuts, across seeds too) is what a switch costs. Search: every step held to a band
[lo m, hi m] around a step size m, the crispest path in it (each frame at its place, as the gate) kept if its hitch is
<= --hitch and no step is under --stall of the mean; the smallest largest cut for which one exists, by bisection;
then within --slack of it the crispest. DIS picks; Farneback (turn_cut.py) judges.

usage: python -I turn_pool.py <frames 2x dir> <rife samples> <base set> <times.json> <seeds.json> <out set>
         [--k 4] [--bands .6:1,.8:1.02] [--hitch 1.28] [--stall .6] [--slack .03] [--procs 6]
  writes <out set> (base set's frames, the turns' in-betweens replaced), <out set>.times.json, <out set>.pool.json
"""
from __future__ import annotations

import argparse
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import crisp  # noqa: E402
import deghost  # noqa: E402
import fine  # noqa: E402
import retime_drawings as rd  # noqa: E402
import smoothness  # noqa: E402

HITCH, STALL = 1.28, 0.6  # --hitch, --stall: as turn_seeds.py


def reach_path(A: np.ndarray, L: int) -> bool:
    """Is there a path of exactly L edges from node 0 to node N - 1 in the boolean graph A?"""
    r = np.zeros(len(A), bool)
    r[0] = True
    for _ in range(L):
        r = (A & r[:, None]).any(axis=0)
        if not r.any():
            return False
    return bool(r[-1])


def best_path(A: np.ndarray, L: int, gain: np.ndarray) -> tuple[float, list[int]] | None:
    """The path of exactly L edges from 0 to N - 1 in A with the largest sum of gain[step, node] over its inner nodes."""
    N = len(A)
    val = np.full(N, -np.inf)
    val[0] = 0.0
    back = []
    for s in range(L):
        add = gain[s] if s < L - 1 else np.zeros(N)
        cand = np.where(A, val[:, None], -np.inf)  # from i to j
        frm = cand.argmax(axis=0)
        new = cand[frm, np.arange(N)] + add
        back.append(frm)
        val = new
    if not np.isfinite(val[-1]):
        return None
    path, j = [N - 1], N - 1
    for s in range(L - 1, -1, -1):
        j = int(back[s][j])
        path.append(j)
    path = path[::-1]
    return float(val[-1]), path[1:-1]


def one(job: tuple) -> dict:
    frames, rife, base_dense, seeds, out, n, k, t0, L, bands, slack = job
    s = 60
    nodes_j = rd.nodes_for(L)
    a = b = None
    nodes, imgs, small, oks = [], [], [], []
    for seed in seeds:
        a, b, fs, ok, _ = rd.samples(frames, rife, str(base_dense / f"dense-{seed}"), n, k)
        for j in nodes_j:
            if ok[j]:
                nodes.append((seed, j))
                imgs.append(fs[j])
    ta, tb = crisp.tenengrad(a), crisp.tenengrad(b)
    ga, gb = smoothness.tenengrad(fine.one(a)), smoothness.tenengrad(fine.one(b))
    allims = [a, *imgs, b]
    ts = np.array([0.0, *[j / s for _, j in nodes], 1.0])
    N = len(allims)
    small = np.stack([fine.small(x).ravel() for x in allims])
    d = np.stack([np.abs(small - small[i]).mean(axis=1) for i in range(N)])
    g = [cv2.resize(deghost.on_grey(x), None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA) for x in allims]
    h, w = g[0].shape[:2]
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    g8 = [deghost.grey8(x) for x in g]
    cut = np.full((N, N), np.inf, np.float32)
    for i in range(N):
        for j in range(N):
            if ts[j] > ts[i]:
                flow = deghost.DIS.calc(g8[i], g8[j], None)
                back = cv2.remap(g[j], gx + flow[..., 0], gy + flow[..., 1], cv2.INTER_LINEAR,
                                 borderMode=cv2.BORDER_REPLICATE)
                cut[i, j] = float(np.abs(back - g[i]).mean())
    order = ts[None, :] > ts[:, None]
    sharp = np.zeros((L - 1, N))
    for x in range(1, N - 1):
        for i in range(1, L):
            t = i / L
            f = crisp.crisp(allims[x], crisp.TARGET * (ta * (1 - t) + tb * t))
            sharp[i - 1, x] = smoothness.tenengrad(fine.one(f)) / max(ga * (1 - t) + gb * t, 1e-6)
    ms = d[0, N - 1] / L * np.linspace(0.8, 2.0, 80)  # the step size: a path is at least as long as the direct one
    levels = np.unique(cut[np.isfinite(cut)])

    def fits(path: list[int]) -> bool:
        full = [0, *path, N - 1]
        st = np.array([d[full[i], full[i + 1]] for i in range(L)])
        return st.max() / st.mean() <= HITCH and st.min() / st.mean() >= STALL

    def search(C: float) -> tuple[float, list[int]] | None:
        """The crispest path whose cuts are all <= C and that meets the hitch and stall limits, over every band."""
        base = order & (cut <= C)
        found = None
        for lo, hi in bands:
            for m in ms:
                A = base & (d >= lo * m) & (d <= hi * m)
                if not reach_path(A, L):
                    continue
                r = best_path(A, L, sharp)
                if r and fits(r[1]) and (found is None or r[0] > found[0]):
                    found = r
        return found

    def feasible(C: float) -> bool:
        return search(C) is not None

    lo_i, hi_i = 0, len(levels) - 1
    if not feasible(levels[hi_i]):
        return {"pair": k, "ok": False}
    while lo_i < hi_i:
        mid = (lo_i + hi_i) // 2
        lo_i, hi_i = (lo_i, mid) if feasible(levels[mid]) else (mid + 1, hi_i)
    cstar = float(levels[lo_i])
    best = search(cstar * (1 + slack))
    path = best[1]
    full = [0, *path, N - 1]
    steps = [float(d[full[i], full[i + 1]]) for i in range(L)]
    cuts = [float(cut[full[i], full[i + 1]]) for i in range(L)]
    dst = out / "pool"
    dst.mkdir(parents=True, exist_ok=True)
    for i, x in enumerate(path, 1):
        t = i / L
        crisp.save(dst / f"f{t0 + i:04d}.png", crisp.crisp(allims[x], crisp.TARGET * (ta * (1 - t) + tb * t)))
    picked = [nodes[x - 1] for x in path]
    return {"pair": k, "ok": True, "frames": L, "dis_cut": round(max(cuts), 3), "cut_star": round(cstar, 3),
            "hitch": round(max(steps) / np.mean(steps), 3), "stall": round(min(steps) / np.mean(steps), 3),
            "pick": [f"{sd}:{j}" for sd, j in picked], "seeds_used": sorted({sd for sd, _ in picked}),
            "sharp": [round(float(sharp[i, x]), 3) for i, x in enumerate(path)]}


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("frames", "rife", "base", "times", "seeds", "out"):
        ap.add_argument(a, type=Path)
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--bands", default=".6:1,.7:1.05,.75:1.1,.8:1.02,.85:1.08,.65:1.2")
    ap.add_argument("--hitch", type=float, default=1.28)
    ap.add_argument("--stall", type=float, default=0.6)
    ap.add_argument("--slack", type=float, default=0.03)
    ap.add_argument("--procs", type=int, default=6)
    args = ap.parse_args()
    global HITCH, STALL
    HITCH, STALL = args.hitch, args.stall  # forked workers inherit them
    times = json.loads(args.times.read_text())
    n = len(times)
    table = json.loads(args.seeds.read_text())["table"]
    bands = [tuple(float(x) for x in b.split(":")) for b in args.bands.split(",")]
    scratch = args.out.parent / f"{args.out.name}.scratch"
    jobs = []
    for key, rows in table.items():
        k = int(key)
        good = [r for r in rows if r["ok"]] or rows
        seeds = [r["seed"] for r in sorted(good, key=lambda r: r["dis_cut"])[:args.k]]
        jobs.append((args.frames, args.rife, args.rife.parent, seeds, scratch, n, k, times[k], times[k + 1] - times[k],
                     bands, args.slack))
    with Pool(args.procs) as pool:
        res = pool.map(one, jobs, chunksize=1)
    shutil.rmtree(args.out, ignore_errors=True)
    shutil.copytree(args.base, args.out, copy_function=os.link)
    for r in res:
        if not r["ok"]:
            continue
        k = r["pair"]
        for t in range(times[k] + 1, times[k + 1]):
            dst = args.out / f"f{t:04d}.png"
            dst.unlink()  # a hard link to the base set: never write through it
            shutil.copyfile(scratch / "pool" / f"f{t:04d}.png", dst)
        print(k, r["frames"], "frames: dis cut", r["dis_cut"], "hitch", r["hitch"], "stall", r["stall"],
              "seeds", r["seeds_used"])
    (args.out.parent / f"{args.out.name}.times.json").write_text(json.dumps(times))
    (args.out.parent / f"{args.out.name}.pool.json").write_text(json.dumps(res, indent=1))
    print(len(list(args.out.glob("f*.png"))), "frames in", args.out)


if __name__ == "__main__":
    main()
