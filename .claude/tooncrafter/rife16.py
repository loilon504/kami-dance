"""RIFE 4.6's raw frames of a pair at t = i / 15, i = 0..15 (ToonCrafter's 16), clear-ground RGBA through two-ground
matting as interpolate.sh: the start of toon.py --init (SDEdit from RIFE's path).

RIFE's directory mode puts output j at input time j * M / N: with M = 2 inputs (A, B) and N = 30, output j is at
t = j / 15, so outputs 0..15 are the 16 frames (16..29, past B, are dropped).

usage: python -I rife16.py <rife-ncnn-vulkan dir> <frames 2x dir> <out dir> --pairs 107,108 [--gpu 2] [--heldout]
  writes <out>/<k>/{00..15}.png; --heldout: pair k is drawing k-1 -> k+1 (drawing k hidden), as toon.py --heldout
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import matte  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("rife", type=Path)
    ap.add_argument("frames", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--gpu", default="2")
    ap.add_argument("--heldout", action="store_true")
    args = ap.parse_args()
    n = len(list(args.frames.glob("f*.png"))) // 5
    for k in [int(x) for x in args.pairs.split(",")]:
        args.out.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.out) as tmp:
            t = Path(tmp)
            (t / "in").mkdir()
            ka, kb = ((k - 1) % n, (k + 1) % n) if args.heldout else (k, (k + 1) % n)
            shutil.copy(args.frames / f"f{5 * ka:04d}.png", t / "in" / "00000.png")
            shutil.copy(args.frames / f"f{5 * kb:04d}.png", t / "in" / "00001.png")
            matte.split(t / "in", t / "b", t / "w")
            for g in ("b", "w"):
                (t / f"{g}-mid").mkdir()
                subprocess.run([str(args.rife / "rife-ncnn-vulkan"), "-m", str(args.rife / "rife-v4.6"), "-i",
                                str(t / g), "-o", str(t / f"{g}-mid"), "-n", "30", "-g", args.gpu, "-j", "2:2:2"],
                               check=True, capture_output=True)
                (t / f"{g}-keep").mkdir()
                for j in range(16):
                    shutil.move(t / f"{g}-mid" / f"{j + 1:08d}.png", t / f"{g}-keep" / f"{j:02d}.png")
            matte.join(t / "b-keep", t / "w-keep", args.out / str(k))
        print(k, flush=True)


if __name__ == "__main__":
    main()
