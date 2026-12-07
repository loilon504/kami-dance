"""Denser samples of a ToonCrafter turn for fine.py: RIFE 4.6 (PyTorch, vfi.py's two-ground matting) between each two
of ToonCrafter's 16 frames (post.py's <run>/<k>/all/00..15.png, residual fixed), at a quarter, a half and three
quarters. 15 gaps x 4 = 60 steps: sample j = 4 i + m is frame i (m = 0) or RIFE between frames i and i + 1 at m / 4,
written as <out>/p{k:03d}-{j:03d}.png, j = 1..59, for `fine.py --step 60 --no-deghost`. ToonCrafter draws the turn,
RIFE only fills the small gaps between its frames.

usage: CUDA_VISIBLE_DEVICES=2 python -I dense.py <out dir> --pairs 107,108 <post run dir>
"""
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vfi  # noqa: E402


def main() -> None:
    out, run = Path(sys.argv[1]), Path(sys.argv[-1])
    pairs = [int(p) for p in sys.argv[sys.argv.index("--pairs") + 1].split(",")]
    device = torch.device("cuda")
    net = vfi.Rife("4.6", device)
    out.mkdir(parents=True, exist_ok=True)
    for k in pairs:
        fs = [vfi.load(run / str(k) / "all" / f"{i:02d}.png") for i in range(16)]
        jobs = [(fs[i], fs[i + 1], m / 4) for i in range(15) for m in (1, 2, 3)]
        made = []
        for s in range(0, len(jobs), 16):
            made += vfi.infer(net, jobs[s:s + 16], device)
        for i in range(15):
            for m in range(4):
                j = 4 * i + m
                if j == 0:
                    continue
                im = fs[i].astype("uint8") if m == 0 else made[3 * i + m - 1]
                vfi.save(out / f"p{k:03d}-{j:03d}.png", im)
    print(f"{run.name}: {len(pairs)} pairs, 59 samples each, in {out}")


if __name__ == "__main__":
    main()
