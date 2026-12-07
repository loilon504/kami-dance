"""Calm a turn's pops: each in-between blended with its two neighbours drawn onto it along DIS flow (a motion-compensated
temporal filter, as video denoisers do), then crisped back to the drawings' lerp at its place (crisp.py). The change
from frame to frame that motion does not explain (turn_cut.py's cut) is what a pop is; averaging along the motion
keeps the motion and thins the pop. Drawings are never changed. DIS warps; Farneback (turn_cut.py) judges.

usage: python -I temporal.py <set> <times.json> <out set> [--pairs 107,108,109,124,196,290] [--w .2] [--passes 1]
  writes <out set> (the set's frames, those pairs' in-betweens filtered), <out set>.times.json
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import crisp  # noqa: E402
import deghost  # noqa: E402


def premul(im: np.ndarray) -> np.ndarray:
    return np.concatenate([im[..., :3] * im[..., 3:4] / 255, im[..., 3:4]], axis=2)


def unpremul(pm: np.ndarray) -> np.ndarray:
    a = pm[..., 3:4]
    rgb = np.where(a > 1e-3, pm[..., :3] * 255 / np.maximum(a, 1e-3), 0)
    return np.concatenate([np.clip(rgb, 0, 255), np.clip(a, 0, 255)], axis=2)


def warp_onto(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """src (2x RGBA, premultiplied) drawn onto dst's place: DIS flow from dst to src on grey at 1x, scaled to 2x."""
    g = [cv2.resize(deghost.on_grey(unpremul(x)), None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
         for x in (dst, src)]
    flow = deghost.DIS.calc(deghost.grey8(g[0]), deghost.grey8(g[1]), None)
    flow = cv2.resize(flow, (dst.shape[1], dst.shape[0]), interpolation=cv2.INTER_LINEAR) * 2
    h, w = dst.shape[:2]
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    return cv2.remap(src, gx + flow[..., 0], gy + flow[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("set", type=Path)
    ap.add_argument("times", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--pairs", default="107,108,109,124,196,290")
    ap.add_argument("--w", type=float, default=0.2)
    ap.add_argument("--passes", type=int, default=1)
    args = ap.parse_args()
    times = json.loads(args.times.read_text())
    shutil.rmtree(args.out, ignore_errors=True)
    shutil.copytree(args.set, args.out, copy_function=os.link)
    for k in (int(p) for p in args.pairs.split(",")):
        t0, t1 = times[k], times[k + 1]
        L = t1 - t0
        seq = [premul(deghost.load(args.set / f"f{i:04d}.png")) for i in range(t0, t1 + 1)]
        ta, tb = crisp.tenengrad(unpremul(seq[0])), crisp.tenengrad(unpremul(seq[-1]))
        for _ in range(args.passes):
            new = list(seq)
            for i in range(1, L):
                prev, nxt = warp_onto(seq[i - 1], seq[i]), warp_onto(seq[i + 1], seq[i])
                new[i] = (1 - 2 * args.w) * seq[i] + args.w * prev + args.w * nxt
            seq = new
        for i in range(1, L):
            t = i / L
            dst = args.out / f"f{t0 + i:04d}.png"
            dst.unlink()  # a hard link to the base set: never write through it
            crisp.save(dst, crisp.crisp(unpremul(seq[i]), crisp.TARGET * (ta * (1 - t) + tb * t)))
        print(k, L, "frames filtered", flush=True)
    (args.out.parent / f"{args.out.name}.times.json").write_text(json.dumps(times))


if __name__ == "__main__":
    main()
