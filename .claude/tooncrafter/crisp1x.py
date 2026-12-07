"""Crisp the in-betweens as the viewer sees them: at 1x.

crisp.py sharpens each in-between at 2x (unsharp mask, sigma 1.2 px) until its 2x Tenengrad reaches TARGET of the
drawings' lerp. RIFE's softness mid-pair is wider than that mask, so at 1x (the size the gate and the terminal use,
smoothness.load) frames at t near .5 stay at .91-.97 of the drawings while their 2x ratio reads .97. Here each
in-between of a set whose 1x ratio (smoothness.tenengrad of the 1x frame over the drawings' 1x lerp at i / L, exactly
judge_frames.py's crisp) is under --target gets a further unsharp mask at --sigma (2x px; 2.4 = 1.2 at 1x) on its
premultiplied RGBA, its amount found by bisection to reach --target at 1x, at most --max-extra (a frame soft for its
own reason, a RIFE ghost, is not pushed into sharp double lines). Drawings never change, nor the --skip pairs (the
ToonCrafter turns: already crisp, and added detail there is change between frames that motion does not explain).

usage: python -I crisp1x.py <set> <times.json> <out set> [--target .99] [--sigma 2.4] [--max-extra .6]
         [--skip 107,108,109,124,196,290] [--procs 32]
  writes <out set> (the set's frames, sharpened in-betweens replaced), <out set>.times.json, <out set>.crisp1x.json
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")

import cv2  # noqa: E402
import numpy as np  # noqa: E402

cv2.setNumThreads(1)
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import crisp  # noqa: E402
import fine  # noqa: E402
import smoothness  # noqa: E402

STEPS = 10


def sharpen(im: np.ndarray, amount: float, sigma: float) -> np.ndarray:
    """crisp.sharpen at another sigma: unsharp mask on premultiplied RGBA, colour held under alpha."""
    a = im[..., 3:4] / 255
    pm = np.concatenate([im[..., :3] * a, im[..., 3:4]], axis=2)
    pm = pm + amount * (pm - cv2.GaussianBlur(pm, (0, 0), sigma))
    alpha = np.clip(pm[..., 3:4], 0, 255)
    rgb = np.clip(pm[..., :3], 0, alpha)
    an = alpha / 255
    out = np.concatenate([np.where(an > 1 / 255, rgb / np.maximum(an, 1e-6), 0), alpha], axis=2)
    out[out[..., 3] < 4] = 0
    return out


def ten1x(im: np.ndarray) -> float:
    return smoothness.tenengrad(fine.one(im))


def one_pair(job: tuple) -> list[dict]:
    src, total, k, t0, L, target, sigma, max_extra = job
    ims = [crisp.load(src / f"f{(t0 + i) % total:04d}.png") for i in range(L + 1)]
    ta, tb = ten1x(ims[0]), ten1x(ims[L])
    res = []
    for i in range(1, L):
        t = i / L
        want = target * (ta * (1 - t) + tb * t)
        f = ims[i]
        r0 = ten1x(f) / max(ta * (1 - t) + tb * t, 1e-6)
        if ten1x(f) >= want:
            continue
        lo, hi = 0.0, max_extra
        if ten1x(sharpen(f, hi, sigma)) >= want:
            for _ in range(STEPS):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if ten1x(sharpen(f, mid, sigma)) < want else (lo, mid)
        out = sharpen(f, hi, sigma)
        res.append({"frame": (t0 + i) % total, "pair": k, "t": round(t, 3), "amount": round(hi, 3),
                    "before": round(r0, 4), "after": round(ten1x(out) / max(ta * (1 - t) + tb * t, 1e-6), 4),
                    "img": out})
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("set", type=Path)
    ap.add_argument("times", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--target", type=float, default=0.99)
    ap.add_argument("--sigma", type=float, default=2.4)
    ap.add_argument("--max-extra", type=float, default=0.6)
    ap.add_argument("--skip", default="107,108,109,124,196,290")
    ap.add_argument("--procs", type=int, default=32)
    args = ap.parse_args()
    times = json.loads(args.times.read_text())
    total = len(list(args.set.glob("f*.png")))
    n = len(times)
    jobs = [(args.set, total, k, times[k], (times[(k + 1) % n] + (total if k == n - 1 else 0)) - times[k],
             args.target, args.sigma, args.max_extra) for k in range(n)
            if k not in {int(x) for x in args.skip.split(",") if x}]
    with Pool(args.procs) as pool:
        res = [r for rs in pool.map(one_pair, jobs, chunksize=2) for r in rs]
    shutil.rmtree(args.out, ignore_errors=True)
    shutil.copytree(args.set, args.out, copy_function=os.link)
    for r in res:
        dst = args.out / f"f{r['frame']:04d}.png"
        dst.unlink()  # a hard link to the base set: never write through it
        crisp.save(dst, r.pop("img"))
    (args.out.parent / f"{args.out.name}.times.json").write_text(json.dumps(times))
    (args.out.parent / f"{args.out.name}.crisp1x.json").write_text(json.dumps(res, indent=1))
    am = np.array([r["amount"] for r in res]) if res else np.zeros(1)
    print(len(res), "frames sharpened; amount p50", np.percentile(am, 50).round(3), "p95", np.percentile(am, 95).round(3),
          "at the cap", int((am >= args.max_extra - 1e-6).sum()))


if __name__ == "__main__":
    main()
