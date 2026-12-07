"""rife16.py's 16 frames through tools/deghost.py (each at its own t = i/15): an SDEdit start with no half-clear
dissolve, which on the sky-blue key reads as pale blue cloth (seen at strength .5 from the raw frames).

usage: python -I deghost16.py <rife16 dir> <out dir> --pairs 107,108
"""
from __future__ import annotations

import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import deghost  # noqa: E402


def one(job: tuple[Path, Path, int]) -> None:
    src, out, k = job
    fs = [deghost.load(src / str(k) / f"{i:02d}.png") for i in range(16)]
    (out / str(k)).mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(fs):
        g = f if i in (0, 15) else deghost.fix(f, fs[0], fs[15], i / 15)
        deghost.save(out / str(k) / f"{i:02d}.png", g)


if __name__ == "__main__":
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    pairs = [int(p) for p in sys.argv[sys.argv.index("--pairs") + 1].split(",")]
    with Pool() as pool:
        pool.map(one, [(src, out, k) for k in pairs])
    print("ok")
