"""RIFE 4.6 (rife-ncnn-vulkan, as tools/interpolate.sh) at a fine step: S - 1 frames inside every pair, at
t = j / S, through two-ground matting. The raw material for re-timing each pair by its own motion (fine.py).

RIFE's directory mode puts output j at input time j * M / N; with the M drawings of a run of pairs and N = S * M,
output j is at j / S. The pairs are cut into one run per GPU, run side by side.

usage: python -I samples_rife.py <rife-ncnn-vulkan dir> <frames 2x dir> <out dir> [--step 60] [--gpus 1,2,3]
         [--model rife-v4.6]
  writes <out>/p{k:03d}-{j:03d}.png for every pair k and j = 1 .. S-1
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import matte  # noqa: E402


def run(job: tuple) -> str:
    rife, model, frames, out, n, s, gpu, k0, k1 = job
    tmp = out / f".run-{k0:03d}"
    shutil.rmtree(tmp, ignore_errors=True)
    (tmp / "in").mkdir(parents=True)
    m = k1 - k0 + 2
    for i in range(m):
        shutil.copy(frames / f"f{5 * ((k0 + i) % n):04d}.png", tmp / "in" / f"{i:05d}.png")
    matte.split(tmp / "in", tmp / "b", tmp / "w")
    for g in ("b", "w"):
        (tmp / f"{g}-mid").mkdir()
        subprocess.run([str(rife / "rife-ncnn-vulkan"), "-m", str(rife / model), "-i", str(tmp / g), "-o",
                        str(tmp / f"{g}-mid"), "-n", str(s * m), "-g", str(gpu), "-j", "2:4:4"],
                       check=True, capture_output=True)
        (tmp / f"{g}-keep").mkdir()
        for k in range(k0, k1 + 1):
            for j in range(1, s):
                src = tmp / f"{g}-mid" / f"{(k - k0) * s + j + 1:08d}.png"
                shutil.move(src, tmp / f"{g}-keep" / f"p{k:03d}-{j:03d}.png")
    matte.join(tmp / "b-keep", tmp / "w-keep", out)
    shutil.rmtree(tmp)
    return f"{k0}-{k1} on GPU {gpu}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("rife", type=Path)
    ap.add_argument("frames", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--step", type=int, default=60)
    ap.add_argument("--gpus", default="1,2,3,4,5,6,7")
    ap.add_argument("--model", default="rife-v4.6")
    args = ap.parse_args()
    n = len(list(args.frames.glob("f*.png"))) // 5
    gpus = [int(g) for g in args.gpus.split(",")]
    args.out.mkdir(parents=True, exist_ok=True)
    size = -(-n // len(gpus))
    jobs = [(args.rife, args.model, args.frames, args.out, n, args.step, g, k0, min(n, k0 + size) - 1)
            for g, k0 in zip(gpus, range(0, n, size))]
    with Pool(len(jobs)) as pool:
        for r in pool.imap_unordered(run, jobs):
            print(r, flush=True)


if __name__ == "__main__":
    main()
