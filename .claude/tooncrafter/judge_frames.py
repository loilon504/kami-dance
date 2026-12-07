"""Judge a whole loop frame by frame, wherever its drawings fall (tools/smoothness.py assumes drawing k at frame 5k).

Every step between two frames shown in turn, measured two ways: the gate's (blurred premultiplied 1x, x1000/255) and
LPIPS (AlexNet, grey ground, 2x, as judge_motion.py). From the drawings' frames (--times, default 5k):
  pairs     the gate's numbers for each pair, however many frames it has: hitch (largest step over the mean, pairs
            that move), fades (excess half-clear pixels over the drawings', smoothness.FADE), crisp by position
            (tenengrad over the drawings' lerp at the frame's place, binned to the 4 positions of a 5-frame pair);
  speed     every two steps in a row that both move: the larger over the smaller (1 = the same speed); p95, count
            over 2, split where a drawing sits between them and inside pairs. Gate steps and LPIPS steps apart.

usage: python -I judge_frames.py <frames dir> <out.json> [--times times.json] [--threads 32]
"""
from __future__ import annotations

import argparse
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import deghost  # noqa: E402
import smoothness  # noqa: E402

GATE_MOVES = 1.0   # gate units: a step below this is still
LP_MOVES = 0.02    # LPIPS: as accel.py


def frame_info(job: tuple[Path, int]) -> tuple[np.ndarray, float, float]:
    src, i = job
    f = smoothness.load(src / f"f{i:04d}.png")
    return smoothness.blurred(f), smoothness.partial(f[..., 3]), smoothness.tenengrad(f)


def ratios(steps: np.ndarray, moves: float, at_drawing: np.ndarray) -> dict:
    a, b = steps, np.roll(steps, -1)  # step i (frame i -> i+1) and the next
    ok = (a > moves) & (b > moves)
    r = np.maximum(a, b)[ok] / np.minimum(a, b)[ok]
    at = at_drawing[ok]

    def stats(x: np.ndarray) -> dict:
        return {"p50": round(float(np.percentile(x, 50)), 2), "p95": round(float(np.percentile(x, 95)), 2),
                "max": round(float(x.max()), 2), ">2": int((x > 2).sum()), "n": int(len(x))}

    return {"all": stats(r), "at_drawings": stats(r[at]), "inside": stats(r[~at])}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("frames", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--times", type=Path, default=None)
    ap.add_argument("--threads", type=int, default=32)
    args = ap.parse_args()
    total = len(list(args.frames.glob("f*.png")))
    times = json.loads(args.times.read_text()) if args.times else list(range(0, total, 5))
    n = len(times)
    with Pool(64) as pool:
        info = pool.map(frame_info, [(args.frames, i) for i in range(total)], chunksize=8)
    bl = [x[0] for x in info]
    gate = np.array([float(np.abs(bl[i] - bl[(i + 1) % total]).mean()) * 1000 / 255 for i in range(total)])
    import lpips
    import torch
    torch.set_num_threads(args.threads)
    net = lpips.LPIPS(net="alex", verbose=False)

    def tens(i: int) -> torch.Tensor:
        return torch.from_numpy(deghost.on_grey(deghost.load(args.frames / f"f{i % total:04d}.png"))).permute(2, 0, 1)[None] / 127.5 - 1

    lp = np.zeros(total)
    with torch.inference_mode():
        prev = tens(0)
        for s in range(0, total, 32):
            cur = [tens(i) for i in range(s + 1, min(s + 33, total + 1))]
            a = torch.cat([prev] + cur[:-1])
            b = torch.cat(cur)
            lp[s:s + len(cur)] = net(a, b).flatten().numpy()
            prev = cur[-1]
    # step i runs from frame i to i + 1; a drawing at frame d sits between steps d - 1 and d (ratio index d - 1)
    at_drawing = np.zeros(total, bool)
    for d in times:
        at_drawing[(d - 1) % total] = True
    pairs = []
    for k in range(n):
        a, b = times[k], times[(k + 1) % n] + (total if k == n - 1 else 0)
        idx = [i % total for i in range(a, b)]
        st = gate[idx]
        mean = float(st.mean())
        base = max(info[a % total][1], info[b % total][1])
        ta, tb = info[a % total][2], info[b % total][2]
        L = b - a
        pairs.append({"pair": k, "frames": L, "steps": [round(float(x), 2) for x in st],
                      "hitch": round(float(st.max()) / mean, 2) if mean >= smoothness.MOVES else None,
                      "excess": [round(info[(a + i) % total][1] - base, 3) for i in range(1, L)],
                      "crisp": [(i / L, round(info[(a + i) % total][2] / max(1e-6, ta * (1 - i / L) + tb * i / L), 3))
                                for i in range(1, L)]})
    hitches = [p["hitch"] for p in pairs if p["hitch"] is not None]
    crisp = [c for p in pairs for c in p["crisp"]]
    bins = [[v for t, v in crisp if (b - 0.5) / 5 < t <= (b + 0.5) / 5] for b in range(1, 5)]
    summary = {"frames": total, "pairs": n, "hitch_p95": round(float(np.percentile(hitches, 95)), 2),
               "hitch_max": max(hitches), "fades": sum(e > smoothness.FADE for p in pairs for e in p["excess"]),
               "crisp_by_position": [round(float(np.mean(b)), 3) for b in bins],
               "speed_gate": ratios(gate, GATE_MOVES, at_drawing), "speed_lpips": ratios(lp, LP_MOVES, at_drawing)}
    args.out.write_text(json.dumps({"summary": summary, "gate": gate.round(3).tolist(), "lp": lp.round(4).tolist(),
                                    "times": times, "pairs": pairs}))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
