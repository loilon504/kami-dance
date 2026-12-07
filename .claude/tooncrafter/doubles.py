"""Doubled objects in a turn's in-betweens: her dark-blue backpack (and collar) drawn twice, as ToonCrafter sometimes
dissolves it between two places instead of moving it. Counts the dark-blue blobs at least max(600 px, a quarter of the
largest in the two drawings) at 2x; an in-between with more such blobs than either drawing is a double.

usage: python -I doubles.py <frames 2x dir> <seeds.json from turn_seeds.py> <scratch dir> <times.json>
  prints, per turn, each ok seed's DIS cut and its doubled frames; writes <seeds.json>.doubles.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import deghost  # noqa: E402


def blobs(p: Path) -> list[int]:
    im = deghost.load(p)
    b, g, r, a = (im[..., i].astype(np.float32) for i in range(4))
    m = ((b > 90) & (r < 100) & (g < 110) & (b > r + 50) & (a > 128)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    _, _, st, _ = cv2.connectedComponentsWithStats(m)
    return sorted((int(x) for x in st[1:, cv2.CC_STAT_AREA]), reverse=True)


def main() -> None:
    frames, seeds_json, scratch, times_json = (Path(a) for a in sys.argv[1:5])
    table = json.loads(seeds_json.read_text())["table"]
    times = json.loads(times_json.read_text())
    out = {}
    for key, rows in table.items():
        k = int(key)
        ends = [blobs(frames / f"f{5 * x:04d}.png") for x in (k, k + 1)]
        thr = max(600, max(e[0] if e else 0 for e in ends) // 4)
        limit = max(sum(x >= thr for x in e) for e in ends)
        out[k] = {}
        for r in sorted(rows, key=lambda r: r["dis_cut"]):
            if not r["ok"]:
                continue
            counts = [sum(x >= thr for x in blobs(scratch / r["seed"] / f"f{i:04d}.png"))
                      for i in range(times[k] + 1, times[k + 1])]
            out[k][r["seed"]] = {"dis_cut": r["dis_cut"], "counts": counts, "double": any(c > limit for c in counts)}
        clean = [s for s, v in out[k].items() if not v["double"]]
        print(k, "limit", limit, "thr", thr, "ok seeds", len(out[k]), "doubled", len(out[k]) - len(clean),
              "best clean", clean[:3], [out[k][s]["dis_cut"] for s in clean[:3]])
    Path(f"{seeds_json}.doubles.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
