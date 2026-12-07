"""Pick a ToonCrafter seed per turn pair, by an instrument other than the judges'.

For every seed run (post.py's <run>/<k>/all/01..14.png) the turns are re-timed into a copy of a base frame set with
fine.py (--step 15 --no-deghost --pick minimax --crisp-pick), the copy is gated (tools/smoothness.py) and every turn
step gets a DIS cut: frame i+1 warped onto frame i with deghost.py's DIS flow, mean |error| on grey at 1x (the
judges use Farneback flow, judge_motion.py). Per pair, of the seeds with no fade there, a gate hitch <= HITCH and no
crispness under the base's, the one with the smallest largest DIS cut is kept.

usage: python -I seeds.py <frames 2x dir> <base set> <work dir> <out set> --pairs 107,108 <label=post run dir>...
         [--dense]   (then each label=dir is dense.py's samples, 59 a pair, re-timed at --step 60)
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[1] / "tools"))
import deghost  # noqa: E402

PY = sys.executable
HITCH = 1.3
FADE = 0.11  # tools/smoothness.py's FADE


def dis_cut(job: tuple[Path, int]) -> tuple[int, list[float]]:
    d, k = job
    fs = [cv2.resize(deghost.on_grey(deghost.load(d / f"f{5 * k + i:04d}.png")), None, fx=0.5, fy=0.5,
                     interpolation=cv2.INTER_AREA) for i in range(6)]
    out = []
    for a, b in zip(fs, fs[1:]):
        flow = deghost.DIS.calc(deghost.grey8(a), deghost.grey8(b), None)
        h, w = a.shape[:2]
        gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        back = cv2.remap(b, gx + flow[..., 0], gy + flow[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        out.append(round(float(np.abs(back - a).mean()), 3))
    return k, out


def build(job: tuple) -> tuple[str, dict]:
    frames, base, work, label, run, pairs, dense = job
    samples, out = work / f"samples-{label}", work / label
    shutil.rmtree(out, ignore_errors=True)
    if dense:  # run is already a samples dir (dense.py), 59 a pair
        samples, step = run, "60"
    else:
        step = "15"
        shutil.rmtree(samples, ignore_errors=True)
        samples.mkdir(parents=True)
        for k in pairs:
            for j in range(1, 15):
                os.symlink((run / str(k) / "all" / f"{j:02d}.png").resolve(), samples / f"p{k:03d}-{j:03d}.png")
    subprocess.run(["cp", "-al", str(base), str(out)], check=True)
    for k in pairs:  # hard links share the file: fine.py would write through to the base
        for i in range(1, 5):
            (out / f"f{5 * k + i:04d}.png").unlink()
    subprocess.run([PY, "-I", str(here / "fine.py"), str(frames), str(samples), str(out), "--pairs",
                    ",".join(map(str, pairs)), "--step", step, "--no-deghost", "--no-fade", "--pick", "minimax", "--crisp-pick",
                    "--procs", "6"], check=True, capture_output=True)
    env = dict(os.environ, OMP_NUM_THREADS="4")
    gate = json.loads(subprocess.run([PY, "-I", str(here.parents[1] / "tools" / "smoothness.py"), str(out), "--json",
                                      str(work / f"{label}.gate.json")], capture_output=True, text=True,
                                     env=env).stdout.strip().splitlines()[-1])  # exit 1 when the set fails
    rows = {p["pair"]: p for p in json.loads((work / f"{label}.gate.json").read_text())["pairs"]}
    return label, {"gate": gate, "pairs": {k: rows[k] for k in pairs}}


def main() -> None:
    frames, base, work, final = (Path(a) for a in sys.argv[1:5])
    pairs = [int(p) for p in sys.argv[sys.argv.index("--pairs") + 1].split(",")]
    dense = "--dense" in sys.argv
    runs = dict(a.split("=", 1) for a in sys.argv[sys.argv.index("--pairs") + 2:] if a != "--dense")
    work.mkdir(parents=True, exist_ok=True)
    base_rows = {p["pair"]: p for p in json.loads(Path(f"{base}.gate.json").read_text())["pairs"]}
    with Pool(len(runs)) as pool:
        built = dict(pool.map(build, [(frames, base, work, lab, Path(r), pairs, dense) for lab, r in runs.items()]))
        cuts = {lab: dict(pool.map(dis_cut, [(work / lab, k) for k in pairs])) for lab in runs}
    table, choice = {}, {}
    for k in pairs:
        table[k] = []
        for lab in runs:
            r = built[lab]["pairs"][k]
            ok = max(r["excess"]) <= FADE and r["hitch"] <= HITCH \
                and min(r["crisp"]) >= min(base_rows[k]["crisp"]) - 0.02
            table[k].append({"seed": lab, "dis_cut_max": max(cuts[lab][k]), "hitch": r["hitch"], "crisp": r["crisp"],
                             "excess": max(r["excess"]), "ok": bool(ok)})
        good = [x for x in table[k] if x["ok"]] or table[k]
        choice[k] = min(good, key=lambda x: x["dis_cut_max"])["seed"]
    shutil.rmtree(final, ignore_errors=True)
    subprocess.run(["cp", "-al", str(base), str(final)], check=True)
    for k in pairs:
        for i in range(1, 5):
            dst = final / f"f{5 * k + i:04d}.png"
            dst.unlink()
            os.link(work / choice[k] / f"f{5 * k + i:04d}.png", dst)
    (work / "seeds.json").write_text(json.dumps({"choice": choice, "table": table}, indent=1))
    for k in pairs:
        print(k, "->", choice[k], [(x["seed"], x["dis_cut_max"], x["hitch"], x["ok"]) for x in
                                   sorted(table[k], key=lambda x: x["dis_cut_max"])][:5])


if __name__ == "__main__":
    main()
