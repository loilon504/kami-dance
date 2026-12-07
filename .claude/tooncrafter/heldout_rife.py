"""RIFE 4.6's held-out guesses at given times: hide drawing j, make j-1 -> j+1 at t, as interpolate.sh would (two-ground
matting, tools/matte.py), for comparing with ToonCrafter's at the same t (its 16 frames have no t = .5: 7/15, 8/15).

usage: python -I heldout_rife.py <rife-ncnn-vulkan dir> <frames 2x dir> <out dir> --drawings 107,108 [--times 7,8]
         [--gpu 2]     times are frames of 15 (7 -> t = 7/15); 'half' is t = .5. Writes <out>/h{j:04d}-{tt}.png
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
    ap.add_argument("--drawings", required=True)
    ap.add_argument("--times", default="7,8,half")
    ap.add_argument("--gpu", default="2")
    args = ap.parse_args()
    n = len(list(args.frames.glob("f*.png"))) // 5
    args.out.mkdir(parents=True, exist_ok=True)
    for j in [int(x) for x in args.drawings.split(",")]:
        with tempfile.TemporaryDirectory(dir=args.out) as tmp:
            t = Path(tmp)
            (t / "in").mkdir()
            shutil.copy(args.frames / f"f{5 * ((j - 1) % n):04d}.png", t / "in" / "a.png")
            shutil.copy(args.frames / f"f{5 * ((j + 1) % n):04d}.png", t / "in" / "b.png")
            matte.split(t / "in", t / "b", t / "w")
            for tt in args.times.split(","):
                step = 0.5 if tt == "half" else int(tt) / 15
                for g in ("b", "w"):
                    (t / f"{g}-out").mkdir(exist_ok=True)
                    subprocess.run([str(args.rife / "rife-ncnn-vulkan"), "-0", str(t / g / "a.png"), "-1",
                                    str(t / g / "b.png"), "-o", str(t / f"{g}-out" / f"h{j:04d}-{tt}.png"),
                                    "-m", str(args.rife / "rife-v4.6"), "-s", f"{step:.6f}", "-g", args.gpu],
                                   check=True, capture_output=True)
            matte.join(t / "b-out", t / "w-out", args.out)
        print(j, flush=True)


if __name__ == "__main__":
    main()
