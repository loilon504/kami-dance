"""Score held-out in-betweens against the artist's drawings: PSNR and SSIM on her (grey ground), over her silhouette.

usage: python -I heldout_score.py <truth dir> <guess dir> <out.json> [--hard pairs.json]
  --hard: a judge json; also reports the drawings next to its pairs flagged (holds or ghost > 150)
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import judge  # noqa: E402


def ssim(a: np.ndarray, b: np.ndarray, mask: np.ndarray) -> float:
    a, b = a.astype(np.float64), b.astype(np.float64)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    blur = lambda x: cv2.GaussianBlur(x, (11, 11), 1.5)
    ma, mb = blur(a), blur(b)
    va, vb, cov = blur(a * a) - ma * ma, blur(b * b) - mb * mb, blur(a * b) - ma * mb
    s = ((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma * ma + mb * mb + c1) * (va + vb + c2))
    return float(s[mask].mean())


def main() -> None:
    args = sys.argv[1:]
    truth, guess, out = Path(args[0]), Path(args[1]), Path(args[2])
    rows = {}
    for path in sorted(guess.glob("f*.png")):
        t, g = judge.load(truth / path.name, 1), judge.load(path, 1)
        mask = (t[..., 3] > 16) | (g[..., 3] > 16)
        tg, gg = judge.on_grey(t), judge.on_grey(g)
        mse = float(((tg - gg) ** 2)[mask].mean())
        psnr = 10 * np.log10(255 ** 2 / max(mse, 1e-6))
        s = ssim(judge.grey8(tg), judge.grey8(gg), mask)
        rows[int(path.stem[1:])] = {"psnr": round(psnr, 2), "ssim": round(s, 4)}
    summary = {
        "n": len(rows),
        "psnr_mean": round(float(np.mean([r["psnr"] for r in rows.values()])), 2),
        "ssim_mean": round(float(np.mean([r["ssim"] for r in rows.values()])), 4),
        "psnr_p10": round(float(np.percentile([r["psnr"] for r in rows.values()], 10)), 2),
    }
    if "--hard" in args:
        pairs = json.load(open(args[args.index("--hard") + 1]))["pairs"]
        hard = {p["pair"] for p in pairs if p["holds"] > 0 or max(p["ghost"]) > 150}
        near = [k for k in rows if k in hard or (k - 1) in hard]
        summary["hard_n"] = len(near)
        summary["hard_psnr"] = round(float(np.mean([rows[k]["psnr"] for k in near])), 2)
        summary["hard_ssim"] = round(float(np.mean([rows[k]["ssim"] for k in near])), 4)
    out.write_text(json.dumps({"summary": summary, "rows": rows}))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
