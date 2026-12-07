"""A second, independent picker's flow for the turns: RAFT (torchvision raft_large, its own weights) cut along each
seed's picked frames, to pick seeds by two flows instead of one (DIS alone starts to pick its own noise when it
chooses among many seeds). The cut is turn_cut.py's: the change from one frame to the next that the flow does not
explain, grey ground, 1x; the largest along the turn, drawings at both ends included.

usage: CUDA_VISIBLE_DEVICES=2 python -I raft_cut.py <frames 2x dir> <seeds.json> <scratch dir> <times.json> <out.json>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from torchvision.models.optical_flow import Raft_Large_Weights, raft_large

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import deghost  # noqa: E402


def grey(p: Path) -> np.ndarray:
    return cv2.resize(deghost.on_grey(deghost.load(p)), None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)


def main() -> None:
    frames, seeds_json, scratch, times_json, out = (Path(a) for a in sys.argv[1:6])
    table = json.loads(seeds_json.read_text())["table"]
    times = json.loads(times_json.read_text())
    dev = torch.device("cuda")
    net = raft_large(weights=Raft_Large_Weights.DEFAULT).to(dev).eval()

    def tens(im: np.ndarray) -> torch.Tensor:
        t = torch.from_numpy(im.astype(np.float32) / 127.5 - 1).permute(2, 0, 1)[None]
        h, w = t.shape[2:]
        return F.pad(t, (0, (8 - w % 8) % 8, 0, (8 - h % 8) % 8), mode="replicate").to(dev)

    def cut(a: np.ndarray, b: np.ndarray) -> float:
        with torch.inference_mode():
            flow = net(tens(a), tens(b))[-1][0].cpu().numpy()[:, : a.shape[0], : a.shape[1]]
        h, w = a.shape[:2]
        gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        back = cv2.remap(b, gx + flow[0], gy + flow[1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return float(np.abs(back - a).mean())

    res: dict[str, dict[str, float]] = {}
    for key, rows in table.items():
        k = int(key)
        a, b = grey(frames / f"f{5 * k:04d}.png"), grey(frames / f"f{5 * (k + 1):04d}.png")
        res[key] = {}
        for r in rows:
            if not r["ok"]:
                continue
            seq = [a, *[grey(scratch / r["seed"] / f"f{i:04d}.png") for i in range(times[k] + 1, times[k + 1])], b]
            res[key][r["seed"]] = round(max(cut(seq[i], seq[i + 1]) for i in range(len(seq) - 1)), 3)
        print(k, len(res[key]), "seeds; least RAFT cut", sorted(res[key].items(), key=lambda x: x[1])[:3], flush=True)
    out.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
