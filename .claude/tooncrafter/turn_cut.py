"""The turns' cut, frame by frame, wherever the drawings fall: for each turn pair, the change between two frames in a
row that Farneback flow does not explain (judge_motion.py's cut), its largest and median step; summed over the turns.

usage: python -I turn_cut.py <frames dir> [--times times.json] [--pairs 107,108,109,124,196,290]
"""
from __future__ import annotations

import json
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import deghost  # noqa: E402


def grey(p: Path) -> np.ndarray:
    return cv2.resize(deghost.on_grey(deghost.load(p)), None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)


def cut(job: tuple[Path, int, int]) -> float:
    d, i, j = job
    a, b = grey(d / f"f{i:04d}.png"), grey(d / f"f{j:04d}.png")
    flow = cv2.calcOpticalFlowFarneback(deghost.grey8(a), deghost.grey8(b), None, 0.5, 4, 15, 5, 7, 1.5, 0)
    h, w = a.shape[:2]
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    back = cv2.remap(b, gx + flow[..., 0], gy + flow[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return float(np.abs(back - a).mean())


def main() -> None:
    d = Path(sys.argv[1])
    total = len(list(d.glob("f*.png")))
    times = json.loads(Path(sys.argv[sys.argv.index("--times") + 1]).read_text()) if "--times" in sys.argv \
        else list(range(0, total, 5))
    pairs = [int(p) for p in (sys.argv[sys.argv.index("--pairs") + 1] if "--pairs" in sys.argv
                              else "107,108,109,124,196,290").split(",")]
    rows, tot = {}, 0.0
    with Pool(48) as pool:
        for k in pairs:
            a, b = times[k], times[k + 1]
            cs = pool.map(cut, [(d, i, i + 1) for i in range(a, b)])
            rows[k] = {"frames": b - a, "max": round(max(cs), 2), "median": round(float(np.median(cs)), 2)}
            tot += max(cs)
    print(json.dumps({"turn_cut": round(tot, 1), "pairs": rows}))


if __name__ == "__main__":
    main()
