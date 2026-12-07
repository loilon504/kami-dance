"""A whole 2x frame set: the shipped frames, with chosen pairs' in-betweens taken from judged runs (the crisped ones
judge_pairs.py keeps in <run>/<k>/crisped/), hard-linked where unchanged. Then run tools/smoothness.py on it.

usage: python -I assemble.py <frames 2x dir> <out dir> <k=run dir>...   e.g. 108=.claude/work/post/sd0.8-ra
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def main() -> None:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    picks = {int(k): Path(d) for k, d in (a.split("=", 1) for a in sys.argv[3:])}
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for p in sorted(src.glob("f*.png")):
        os.link(p, out / p.name)
    for k, run in picks.items():
        for i in range(1, 5):
            name = f"f{5 * k + i:04d}.png"
            (out / name).unlink()
            shutil.copy(run / str(k) / "crisped" / name, out / name)
    print(f"{len(picks)} pairs replaced in {out}: {sorted(picks)}")


if __name__ == "__main__":
    main()
