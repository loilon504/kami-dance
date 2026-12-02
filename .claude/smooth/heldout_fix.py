"""Does deghost (and crisp) bring RIFE's held-out in-betweens closer to the artist's drawing, by LPIPS?

For each drawing k: RIFE's guess of it from k-1 and k+1 (heldout.sh output) as it is, de-ghosted toward k-1 and
toward k+1 (at t = .5 the nearer side is a coin toss: both are scored, and their mean), and each of those crisped.
Scored against drawing k on a grey ground: LPIPS (AlexNet, lower is closer, a learned perceptual distance), SSIM,
PSNR. Pairs whose guess has a ghost (judge.ghost area > 0 at 1x) are reported apart: there deghost changes something.

usage: python -I heldout_fix.py <drawings dir> <heldout dir> <out.json>
"""
import json
import sys
from pathlib import Path

import lpips
import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
import crisp  # noqa: E402
import deghost  # noqa: E402
import heldout_score  # noqa: E402
import judge  # noqa: E402
import judge2  # noqa: E402

torch.set_num_threads(8)
NET = lpips.LPIPS(net="alex", verbose=False)


def tensor(im: np.ndarray) -> torch.Tensor:
    rgb = judge.on_grey(im) / 127.5 - 1
    return torch.from_numpy(rgb.transpose(2, 0, 1)[None].astype(np.float32))


def scores(truth: np.ndarray, guess: np.ndarray) -> tuple[float, float, float]:
    with torch.no_grad():
        lp = float(NET(tensor(truth), tensor(guess)))
    mask = (truth[..., 3] > 16) | (guess[..., 3] > 16)
    tg, gg = judge.on_grey(truth), judge.on_grey(guess)
    mse = float(((tg - gg) ** 2)[mask].mean())
    return lp, heldout_score.ssim(judge.grey8(tg), judge.grey8(gg), mask), 10 * np.log10(255**2 / max(mse, 1e-6))


def main() -> None:
    draw, held, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    n = len(list(draw.glob("f*.png")))
    rows = {}
    for k in range(n):
        truth = judge.load(draw / f"f{k:04d}.png", 1)
        a = judge.load(draw / f"f{(k - 1) % n:04d}.png", 1)
        b = judge.load(draw / f"f{(k + 1) % n:04d}.png", 1)
        raw = judge.load(held / f"f{k:04d}.png", 1)
        area, _ = judge.ghost(*(judge_scale(x) for x in (raw, a, b)))
        target = 0.97 * (judge2.tenengrad(a) + judge2.tenengrad(b)) / 2
        va = deghost.fix(raw, a, b, 0.4)[0]
        vb = deghost.fix(raw, a, b, 0.6)[0]
        variants = {
            "raw": raw,
            "deghost_a": va,
            "deghost_b": vb,
            "crisp_raw": crisp.crisp(raw, target),
            "crisp_a": crisp.crisp(va, target),
            "crisp_b": crisp.crisp(vb, target),
        }
        rows[k] = {"ghost": area, **{name: [round(x, 4) for x in scores(truth, v)] for name, v in variants.items()}}
        if k % 50 == 0:
            print(k, file=sys.stderr)
    out.write_text(json.dumps(rows))
    report(rows)


def judge_scale(x: np.ndarray) -> np.ndarray:
    import cv2

    return cv2.resize(x, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)


def report(rows: dict) -> None:
    for subset, keep in (("all", lambda r: True), ("ghosted", lambda r: r["ghost"] > 0)):
        rs = [r for r in rows.values() if keep(r)]
        line = {"subset": subset, "n": len(rs)}
        for name in ("raw", "deghost", "crisp_raw", "crisp"):
            if name in ("deghost", "crisp"):
                pick = lambda r, i: (r[f"{name}_a"][i] + r[f"{name}_b"][i]) / 2  # noqa: E731
            else:
                pick = lambda r, i: r[name][i]  # noqa: E731
            line[name] = [round(float(np.mean([pick(r, i) for r in rs])), 4) for i in range(3)]
        print(json.dumps(line))


if __name__ == "__main__":
    main()
