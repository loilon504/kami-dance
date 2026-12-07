"""A second judge of a whole frame set, apart from tools/smoothness.py (whose blurred-L1 steps fine.py evens out):

  lp     LPIPS (AlexNet, grey ground, 2x) between each two frames shown in turn: how big each step looks. Per pair
         lp_hitch = largest of its five over their mean (1 = even); summary p95 and max over pairs that move.
  cut    the part of each step that motion does not explain: frame i+1 warped back onto frame i by Farneback flow
         (OpenCV, not the DIS flow deghost.py uses), mean |error| at 1x on grey, levels. A cut, where a face swaps
         for the back of a head in one frame, leaves a large unexplained change. Per pair its largest step's.

usage: python -I judge_motion.py <frames dir> <out.json> [--pairs 107,108] [--threads 32]
"""
from __future__ import annotations

import argparse
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import deghost  # noqa: E402

MOVES = 0.02  # LPIPS mean step below which a pair counts as still


def grey(path: Path) -> np.ndarray:
    im = deghost.load(path)
    return deghost.on_grey(im)


def cut(job: tuple) -> tuple[int, list[float]]:
    src, k, total = job
    fs = [grey(src / f"f{(5 * k + i) % total:04d}.png") for i in range(6)]
    small = [cv2.resize(f, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA) for f in fs]
    out = []
    for a, b in zip(small, small[1:]):
        ga, gb = deghost.grey8(a), deghost.grey8(b)
        flow = cv2.calcOpticalFlowFarneback(ga, gb, None, 0.5, 4, 15, 5, 7, 1.5, 0)
        h, w = ga.shape
        gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        back = cv2.remap(b, gx + flow[..., 0], gy + flow[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        out.append(round(float(np.abs(back - a).mean()), 3))
    return k, out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("frames", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--pairs", default=None)
    ap.add_argument("--threads", type=int, default=32)
    args = ap.parse_args()
    import lpips
    import torch
    torch.set_num_threads(args.threads)
    total = len(list(args.frames.glob("f*.png")))
    n = total // 5
    pairs = [int(p) for p in args.pairs.split(",")] if args.pairs else list(range(n))
    with Pool(min(64, len(pairs))) as pool:
        cuts = dict(pool.map(cut, [(args.frames, k, total) for k in pairs]))
    net = lpips.LPIPS(net="alex", verbose=False)
    cache: dict[int, torch.Tensor] = {}

    def tens(i: int) -> torch.Tensor:
        i %= total
        if i not in cache:
            cache[i] = torch.from_numpy(grey(args.frames / f"f{i:04d}.png")).permute(2, 0, 1)[None] / 127.5 - 1
        return cache[i]

    rows = []
    with torch.inference_mode():
        for k in pairs:
            a = torch.cat([tens(5 * k + i) for i in range(5)])
            b = torch.cat([tens(5 * k + i + 1) for i in range(5)])
            lp = [round(float(x), 4) for x in net(a, b).flatten()]
            mean = sum(lp) / 5
            rows.append({"pair": k, "lp": lp, "lp_hitch": round(max(lp) / mean, 2) if mean >= MOVES else None,
                         "cut": cuts[k], "cut_max": max(cuts[k])})
            if len(cache) > 64:
                cache.clear()
    hs = [r["lp_hitch"] for r in rows if r["lp_hitch"] is not None]
    summary = {"pairs": len(rows), "lp_hitch_p95": round(float(np.percentile(hs, 95)), 2),
               "lp_hitch_max": max(hs), "lp_hitch>2": sum(h > 2 for h in hs),
               "cut_mean": round(float(np.mean([r["cut_max"] for r in rows])), 3)}
    args.out.write_text(json.dumps({"summary": summary, "pairs": rows}))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
