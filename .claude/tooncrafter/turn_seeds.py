"""Pick each turn's ToonCrafter seed again, at the number of frames the turn has in a re-timed set.

seeds.py picked the seeds when every turn had 5 frames; once drawings move (retime_drawings.py) a turn may have 6 to 8.
For each turn pair and each seed's dense samples (samples/dense-s*), retime_drawings.run picks the in-betweens as it
does in the set (--turn-cut: the least DIS-unexplained change among choices even enough for the gate). Of the seeds
whose pick keeps the hitch (fine.small steps) at most --hitch and the crispness (each frame at its place, as the gate)
about the base set's (mean at most --tol lower, the softest frame at most 3 --tol lower; judge_frames.py's json of the
base, --base-json), the one with the smallest largest DIS cut is kept. DIS picks; Farneback (turn_cut.py) judges.

usage: python -I turn_seeds.py <frames 2x dir> <rife samples> <base set> <base times.json> <out set>
         --base-json frames-cand-V2.json [--seeds s1,s2,...] [--hitch 1.25] [--tol .01] [--stall .6] [--no-double]
         [--procs 32]
  writes <out set> (base set's frames, the turns' in-betweens replaced), <out set>.times.json, <out set>.seeds.json
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import doubles  # noqa: E402
import retime_drawings as rd  # noqa: E402

TURNS = (107, 108, 109, 124, 196, 290)


def one(job: tuple) -> tuple[str, int, dict]:
    frames, rife, seed, scratch, n, k, t0, L = job
    out = scratch / seed
    out.mkdir(parents=True, exist_ok=True)
    cache = out / f"meta-{k}-{t0}-{L}.json"
    if cache.exists():  # this seed's pick for this pair at these frames, from an earlier run
        return seed, k, json.loads(cache.read_text())
    meta = rd.run((frames, rife, str(rife.parent / f"dense-{seed}"), out, n, k, t0, L, 0.03, True, None))
    st = np.array(meta["steps"])
    meta["hitch"] = round(float(st.max() / st.mean()), 3)
    cache.write_text(json.dumps(meta))
    return seed, k, meta


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("frames", type=Path)
    ap.add_argument("rife", type=Path)
    ap.add_argument("base", type=Path)
    ap.add_argument("times", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--seeds", default=None)
    ap.add_argument("--hitch", type=float, default=1.25)
    ap.add_argument("--base-json", type=Path, required=True)
    ap.add_argument("--tol", type=float, default=0.01)
    ap.add_argument("--no-double", action="store_true", help="drop seeds whose frames draw the backpack twice")
    ap.add_argument("--stall", type=float, default=0.0, help="a turn's smallest step at least this times its mean")
    ap.add_argument("--procs", type=int, default=32)
    args = ap.parse_args()
    times = json.loads(args.times.read_text())
    n, total = len(times), 5 * len(times)
    seeds = args.seeds.split(",") if args.seeds else sorted(
        p.name[len("dense-"):] for p in args.rife.parent.glob("dense-s*")
        if len(list(p.glob("p*.png"))) >= 59 * len(TURNS))
    scratch = args.out.parent / f"{args.out.name}.scratch"
    jobs = [(args.frames, args.rife, s, scratch, n, k, times[k], times[k + 1] - times[k]) for s in seeds for k in TURNS]
    rd.CUT_CAP, rd.STALL = args.hitch, args.stall  # forked workers inherit them
    scratch = scratch.parent / f"{scratch.name}-h{args.hitch}" if not args.stall else \
        scratch.parent / f"{scratch.name}-h{args.hitch}-st{args.stall}"
    jobs = [(j[0], j[1], j[2], scratch, *j[4:]) for j in jobs]
    with Pool(args.procs) as pool:
        res = pool.map(one, jobs, chunksize=1)
    base = {p["pair"]: [c for _, c in p["crisp"]] for p in json.loads(args.base_json.read_text())["pairs"]}
    ends = {k: [doubles.blobs(args.frames / f"f{5 * x:04d}.png") for x in (k, k + 1)] for k in TURNS}
    thr = {k: max(600, max(e[0] if e else 0 for e in ends[k]) // 4) for k in TURNS}
    limit = {k: max(sum(x >= thr[k] for x in e) for e in ends[k]) for k in TURNS}

    def double(seed: str, k: int) -> bool:  # doubles.py: more large dark-blue blobs than either drawing
        return any(sum(x >= thr[k] for x in doubles.blobs(scratch / seed / f"f{i:04d}.png")) > limit[k]
                   for i in range(times[k] + 1, times[k + 1]))

    table: dict[int, list] = {k: [] for k in TURNS}
    for seed, k, m in res:
        st = np.array(m["steps"])
        ok = bool(m["hitch"] <= args.hitch and st.min() / st.mean() >= args.stall and np.mean(m["sharp"]) >= np.mean(base[k]) - args.tol
              and min(m["sharp"]) >= min(base[k]) - 3 * args.tol)
        if ok and args.no_double:
            ok = not double(seed, k)
        table[k].append({"seed": seed, "dis_cut": m["dis_cut"], "hitch": m["hitch"], "sharp": m["sharp"], "ok": ok})
    choice = {}
    for k in TURNS:
        table[k].sort(key=lambda r: r["dis_cut"])
        good = [r for r in table[k] if r["ok"]] or table[k]
        choice[k] = good[0]["seed"]
    shutil.rmtree(args.out, ignore_errors=True)
    shutil.copytree(args.base, args.out, copy_function=os.link)
    for k in TURNS:
        for t in range(times[k] + 1, times[k + 1]):
            dst = args.out / f"f{t:04d}.png"
            dst.unlink()  # a hard link to the base set: never write through it
            shutil.copyfile(scratch / choice[k] / f"f{t:04d}.png", dst)
    (args.out.parent / f"{args.out.name}.times.json").write_text(json.dumps(times))
    (args.out.parent / f"{args.out.name}.seeds.json").write_text(json.dumps({"choice": choice, "table": table}, indent=1))
    for k in TURNS:
        r = next(x for x in table[k] if x["seed"] == choice[k])
        print(k, times[k + 1] - times[k], "frames:", choice[k], "dis cut", r["dis_cut"], "hitch", r["hitch"],
              "ok", sum(x["ok"] for x in table[k]), "of", len(table[k]))
    print(len(list(args.out.glob("f*.png"))), "frames in", args.out)


if __name__ == "__main__":
    main()
