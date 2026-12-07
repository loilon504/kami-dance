"""Even out the few pairs a set leaves just over a hitch line, measuring each choice exactly as the gate will.

retime_drawings.py picks in-betweens by steps between raw samples (fine.small); the gate measures the saved frames,
crisped at their places and rounded to 8 bits, so a pair can come out a little less even than picked. For each RIFE pair
of the set whose gate hitch is over --over (turns left alone), every choice of its L - 1 in-betweens is measured on the
frames it would save (crisp.crisp at the drawings' lerp at i / L, 8-bit, 1x, smoothness.blurred), and the most even
one is kept if it beats the pair's present hitch and is no more than --floor less crisp (summed over its frames).

usage: python -I fixup.py <frames 2x dir> <rife samples> <set> <times.json> <judge_frames json of the set> <out set>
         [--over 1.15] [--floor .02] [--procs 16]
  writes <out set> (the set's frames, those pairs' in-betweens replaced), <out set>.times.json, <out set>.fixup.json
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import crisp  # noqa: E402
import fine  # noqa: E402
import retime_drawings as rd  # noqa: E402
import smoothness  # noqa: E402

TURNS = {107, 108, 109, 124, 196, 290}


def one_pair(job: tuple) -> dict:
    frames, rife, cur, scratch, n, k, t0, L, floor = job
    a, b, fs, ok, _ = rd.samples(frames, rife, None, n, k)
    nodes = [j for j in rd.nodes_for(L) if ok[j]]
    ta, tb = crisp.tenengrad(a), crisp.tenengrad(b)
    ga, gb = smoothness.tenengrad(fine.one(a)), smoothness.tenengrad(fine.one(b))
    G = np.zeros((L - 1, len(nodes)), object)
    sharp = np.zeros((L - 1, len(nodes)))
    for i in range(1, L):
        t = i / L
        for x, j in enumerate(nodes):
            f = fine.one(crisp.crisp(fs[j], crisp.TARGET * (ta * (1 - t) + tb * t)))
            G[i - 1, x] = smoothness.blurred(f)
            sharp[i - 1, x] = smoothness.tenengrad(f) / max(ga * (1 - t) + gb * t, 1e-6)
    Ga, Gb = smoothness.blurred(fine.one(a)), smoothness.blurred(fine.one(b))
    N = len(nodes)
    first = np.array([np.abs(Ga - G[0, x]).mean() for x in range(N)])
    last = np.array([np.abs(G[L - 2, x] - Gb).mean() for x in range(N)])
    mid = [np.array([[np.abs(G[i, x] - G[i + 1, y]).mean() if y > x else np.inf for y in range(N)] for x in range(N)])
           for i in range(L - 2)]
    c = np.array(list(itertools.combinations(range(N), L - 1)), np.int32)
    steps = [first[c[:, 0]], *[mid[i][c[:, i], c[:, i + 1]] for i in range(L - 2)], last[c[:, -1]]]
    steps = np.stack(steps, axis=1)
    hitch = steps.max(axis=1) / steps.mean(axis=1)
    gain = sum(sharp[i, c[:, i]] for i in range(L - 1))
    # the present pick, read back from the set
    now = [smoothness.blurred(smoothness.load(cur / f"f{t0 + i:04d}.png")) for i in range(L + 1)]
    now_steps = np.array([np.abs(now[i] - now[i + 1]).mean() for i in range(L)])
    now_hitch = float(now_steps.max() / now_steps.mean())
    now_sharp = sum(smoothness.tenengrad(smoothness.load(cur / f"f{t0 + i:04d}.png")) /
                    max(ga * (1 - i / L) + gb * i / L, 1e-6) for i in range(1, L))
    fit = gain >= now_sharp - floor
    if not fit.any():
        return {"pair": k, "kept": True, "hitch": round(now_hitch, 4)}
    best = int(np.flatnonzero(fit)[np.argmin(hitch[fit])])
    if hitch[best] >= now_hitch - 0.005:
        return {"pair": k, "kept": True, "hitch": round(now_hitch, 4), "best_new": round(float(hitch[best]), 4)}
    dst = scratch / "fix"
    dst.mkdir(parents=True, exist_ok=True)
    for i, x in enumerate(c[best], 1):
        t = i / L
        crisp.save(dst / f"f{t0 + i:04d}.png", crisp.crisp(fs[nodes[x]], crisp.TARGET * (ta * (1 - t) + tb * t)))
    return {"pair": k, "kept": False, "hitch": round(now_hitch, 4), "new": round(float(hitch[best]), 4),
            "sharp": round(float(now_sharp), 3), "new_sharp": round(float(gain[best]), 3),
            "pick": [nodes[x] for x in c[best]]}


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("frames", "rife", "set", "times", "judge", "out"):
        ap.add_argument(a, type=Path)
    ap.add_argument("--over", type=float, default=1.15)
    ap.add_argument("--floor", type=float, default=0.02)
    ap.add_argument("--procs", type=int, default=16)
    args = ap.parse_args()
    times = json.loads(args.times.read_text())
    n = len(times)
    pairs = [p["pair"] for p in json.loads(args.judge.read_text())["pairs"]
             if p["hitch"] is not None and p["hitch"] > args.over - 0.005 and p["pair"] not in TURNS]
    scratch = args.out.parent / f"{args.out.name}.scratch"
    shutil.rmtree(scratch, ignore_errors=True)
    jobs = [(args.frames, args.rife, args.set, scratch, n, k, times[k], times[k + 1] - times[k], args.floor)
            for k in pairs]
    with Pool(args.procs) as pool:
        res = pool.map(one_pair, jobs, chunksize=1)
    shutil.rmtree(args.out, ignore_errors=True)
    shutil.copytree(args.set, args.out, copy_function=os.link)
    for r in res:
        print(json.dumps(r))
        if r["kept"]:
            continue
        k = r["pair"]
        for t in range(times[k] + 1, times[k + 1]):
            dst = args.out / f"f{t:04d}.png"
            dst.unlink()  # a hard link to the base set: never write through it
            shutil.copyfile(scratch / "fix" / f"f{t:04d}.png", dst)
    (args.out.parent / f"{args.out.name}.times.json").write_text(json.dumps(times))
    (args.out.parent / f"{args.out.name}.fixup.json").write_text(json.dumps(res, indent=1))
    print(sum(not r["kept"] for r in res), "of", len(res), "pairs replaced;", len(list(args.out.glob("f*.png"))),
          "frames in", args.out)


if __name__ == "__main__":
    main()
