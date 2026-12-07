"""Judge ToonCrafter's in-betweens pair by pair, next to the shipped RIFE ones, with the shipped gate's own numbers.

For pair k and each run dir (toon.py output, <run>/<k>/f{5k+i}.png): drawing k, the run's four in-betweens through
tools/crisp.py (as pictures.sh would), drawing k+1; then tools/smoothness.py's pair numbers (steps, hitch, excess,
crisp) at 1x. Also `ends`: how far ToonCrafter's own frames 0 and 15, keyed back (rt0, rt15), are from the drawings
(mean |premultiplied RGBA| at 1x, levels): its colour and shape drift, which shows as a jump into and out of the pair.

usage: python -I judge_pairs.py <frames 2x dir> <out.json> --pairs 107,108 <label=run dir>...
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import crisp  # noqa: E402
import smoothness  # noqa: E402


def ends(run: Path, frames: Path, k: int, n: int) -> float | None:
    out = []
    for name, j in (("rt0", k), ("rt15", (k + 1) % n)):
        p = run / str(k) / f"{name}.png"
        if not p.exists():
            return None
        a, b = smoothness.load(p), smoothness.load(frames / f"f{5 * j:04d}.png")
        pa = np.concatenate([a[..., :3] * a[..., 3:4] / 255, a[..., 3:4]], 2)
        pb = np.concatenate([b[..., :3] * b[..., 3:4] / 255, b[..., 3:4]], 2)
        out.append(float(np.abs(pa - pb).mean()))
    return round(float(np.mean(out)), 2)


def judge(frames: Path, k: int, n: int, mids: list[Path] | None) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "in").mkdir()
        (t / "out").mkdir()
        shutil.copy(frames / f"f{5 * k:04d}.png", t / "in" / "f0000.png")
        shutil.copy(frames / f"f{5 * ((k + 1) % n):04d}.png", t / "in" / "f0005.png")
        for i in range(1, 5):
            src = mids[i - 1] if mids else frames / f"f{5 * k + i:04d}.png"
            shutil.copy(src, t / "in" / f"f{i:04d}.png")
        if mids:
            crisp.run((t / "in", t / "out", 0, 6))
        else:  # the shipped frames are crisped already
            for i in range(5):
                shutil.copy(t / "in" / f"f{i:04d}.png", t / "out" / f"f{i:04d}.png")
        shutil.copy(t / "in" / "f0005.png", t / "out" / "f0005.png")
        r = smoothness.pair((t / "out", 0, 6))
        if mids:
            keep = mids[0].parent / "crisped"
            keep.mkdir(exist_ok=True)
            for i in range(1, 5):
                shutil.copy(t / "out" / f"f{i:04d}.png", keep / mids[i - 1].name)
    r["pair"] = k
    return r


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("frames", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--pairs", required=True)
    ap.add_argument("runs", nargs="*")
    args = ap.parse_args()
    n = len(list(args.frames.glob("f*.png"))) // 5
    rows = []
    for k in [int(p) for p in args.pairs.split(",")]:
        rows.append({"pair": k, "run": "rife", **judge(args.frames, k, n, None)})
        for item in args.runs:
            label, run = item.split("=", 1)
            run = Path(run)
            mids = [run / str(k) / f"f{5 * k + i:04d}.png" for i in range(1, 5)]
            if not all(m.exists() for m in mids):
                continue
            rows.append({"pair": k, "run": label, **judge(args.frames, k, n, mids), "ends": ends(run, args.frames, k, n)})
    args.out.write_text(json.dumps(rows))
    for r in rows:
        print(f"{r['pair']:4d} {r['run']:8s} steps {r['steps']} hitch {r['hitch']} excess max {max(r['excess']):+.3f} "
              f"crisp min {min(r['crisp']):.3f} ends {r.get('ends')}")


if __name__ == "__main__":
    main()
