"""Other frame interpolators than the pipeline's RIFE 4.6 ncnn, in PyTorch on one CUDA GPU, through the same
two-ground matting as tools/matte.py (each frame on black and on white, rounded to 8 bits, alpha from the two).

models: rife4.6 rife4.17 rife4.22 rife4.25 rife4.25.heavy rife4.26 rife4.26.heavy (github.com/HolyWu/vs-rife's nets
and weights), gmfss-base gmfss-union (GMFSS Fortuna, anime-trained, github.com/HolyWu/vs-gmfss_fortuna), film
(FILM, large motion, TorchScript export film_net_fp32.pt).

  heldout  every drawing j hidden: drawings j-1 and j+1 at t = .5, written as <out>/h{j:04d}.png (the outside judge:
           heldout_lpips.py against the drawing itself)
  samples  every pair k at t = i / S, i = 1 .. S-1, written as <out>/p{k:03d}-{i:03d}.png (for fine.py)

usage: CUDA_VISIBLE_DEVICES=3 python -I vfi.py <model> <frames 2x dir> <out dir> heldout|samples [--step 60]
         [--pairs 0-417] [--batch 16] [--scale 1] [--ensemble] [--weights finetuned.pt] [--t .5] [--t-json t.json]
"""
from __future__ import annotations

import argparse
import importlib
import json
import math
import sys
import types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F

TOOLS = Path(__file__).resolve().parents[1] / "tools"
RIFE_HEAD = {"4.17": True, "4.22": True, "4.25": True, "4.25.heavy": True, "4.26": True, "4.26.heavy": True}
RIFE_MOD = {"4.25": 64, "4.25.heavy": 64, "4.26": 64, "4.26.heavy": 64}


def package(name: str, path: Path) -> None:
    """Import a repo's model files without its __init__ (which needs VapourSynth)."""
    if name not in sys.modules:
        pkg = types.ModuleType(name)
        pkg.__path__ = [str(path)]
        sys.modules[name] = pkg


class Rife:
    def __init__(self, version: str, device: torch.device, scale: float = 1.0, ensemble: bool = False):
        package("vsrife", TOOLS / "vs-rife" / "vsrife")
        mod = importlib.import_module("vsrife.IFNet_HDv3_v" + version.replace(".", "_"))
        sd = torch.load(TOOLS / "vs-rife" / "vsrife" / "models" / f"flownet_v{version}.pkl", map_location="cpu")
        sd = {k.replace("module.", ""): v for k, v in sd.items() if "module." in k}
        self.net = mod.IFNet(scale, ensemble)
        self.net.load_state_dict(sd, strict=False)
        self.net.eval().to(device)
        self.head = None
        if RIFE_HEAD.get(version):
            self.head = mod.Head()
            self.head.load_state_dict({k.replace("encode.", ""): v for k, v in sd.items() if "encode." in k})
            self.head.eval().to(device)
        self.mod = int(max(RIFE_MOD.get(version, 32), 32 / scale))
        self.device = device

    def __call__(self, a: torch.Tensor, b: torch.Tensor, t: torch.Tensor) -> torch.Tensor:
        n, _, h, w = a.shape
        div = torch.tensor([(w - 1.0) / 2.0, (h - 1.0) / 2.0], dtype=torch.float, device=self.device)
        gx = torch.linspace(-1.0, 1.0, w, device=self.device).view(1, 1, 1, w).expand(n, -1, h, -1)
        gy = torch.linspace(-1.0, 1.0, h, device=self.device).view(1, 1, h, 1).expand(n, -1, -1, w)
        grid = torch.cat([gx, gy], 1)
        ts = t.view(n, 1, 1, 1).expand(n, 1, h, w).contiguous()
        if self.head is not None:
            return self.net(a, b, ts, div, grid, self.head(a), self.head(b))
        return self.net(a, b, ts, div, grid)


class Gmfss:
    def __init__(self, kind: str, device: torch.device):
        package("vsgmfss_fortuna", TOOLS / "vs-gmfss_fortuna" / "vsgmfss_fortuna")
        mod = importlib.import_module("vsgmfss_fortuna.GMFSS")
        self.net = mod.GMFSS(str(TOOLS / "vs-gmfss_fortuna" / "vsgmfss_fortuna" / "models"), kind, 1.0, False)
        self.net.eval().to(device)
        self.mod = 64

    def __call__(self, a: torch.Tensor, b: torch.Tensor, t: torch.Tensor) -> torch.Tensor:
        return self.net(a, b, t.view(-1, 1, 1, 1))


class Film:
    """FILM (google-research/frame-interpolation, large motion), as a TorchScript export (dajes/frame-interpolation-
    pytorch, film_net_fp32.pt): forward(x0, x1, batch_dt) on RGB in [0, 1]."""

    def __init__(self, device: torch.device):
        self.net = torch.jit.load(str(TOOLS / "film" / "film_net_fp32.pt"), map_location=device).eval()
        self.mod = 64

    def __call__(self, a: torch.Tensor, b: torch.Tensor, t: torch.Tensor) -> torch.Tensor:
        return self.net(a, b, t.view(-1, 1))


def model(name: str, device: torch.device, scale: float = 1.0, ensemble: bool = False):
    if name == "film":
        return Film(device)
    if name.startswith("gmfss"):
        return Gmfss(name.split("-")[1], device)
    return Rife(name[4:], device, scale, ensemble)


def load(path: Path) -> np.ndarray:
    return cv2.cvtColor(cv2.imread(str(path), cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA).astype(np.float32)


def grounds(rgba: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    a = rgba[..., 3:4] / 255
    black = rgba[..., :3] * a
    return np.rint(black), np.rint(black + (1 - a) * 255)


def join(black: np.ndarray, white: np.ndarray) -> np.ndarray:
    alpha = np.clip(1 - (white - black).mean(axis=2, keepdims=True) / 255, 0, 1)
    colour = np.where(alpha > 1 / 255, black / np.maximum(alpha, 1e-6), 0)
    rgba = np.rint(np.concatenate([np.clip(colour, 0, 255), alpha * 255], axis=2)).astype(np.uint8)
    rgba[rgba[..., 3] < 4] = 0
    return rgba


def save(path: Path, rgba: np.ndarray) -> None:
    cv2.imwrite(str(path), cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA))


@torch.inference_mode()
def infer(net, jobs: list[tuple[np.ndarray, np.ndarray, float]], device: torch.device) -> list[np.ndarray]:
    """jobs: (rgba a, rgba b, t) -> rgba frames, both grounds in one batch."""
    h, w = jobs[0][0].shape[:2]
    ph, pw = math.ceil(h / net.mod) * net.mod, math.ceil(w / net.mod) * net.mod
    xs, ys, ts = [], [], []
    for a, b, t in jobs:
        for ga, gb in zip(grounds(a), grounds(b)):
            xs.append(ga)
            ys.append(gb)
            ts.append(t)
    def tens(ims):
        x = torch.from_numpy(np.stack(ims)).to(device).permute(0, 3, 1, 2) / 255
        return F.pad(x, (0, pw - w, 0, ph - h))
    out = net(tens(xs), tens(ys), torch.tensor(ts, dtype=torch.float, device=device))
    out = (out[:, :, :h, :w].clamp(0, 1) * 255).round().permute(0, 2, 3, 1).cpu().numpy()
    return [join(out[2 * i], out[2 * i + 1]) for i in range(len(jobs))]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("frames", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("mode", choices=["heldout", "samples"])
    ap.add_argument("--step", type=int, default=60)
    ap.add_argument("--pairs", default=None)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--scale", type=float, default=1.0, help="RIFE's flow scale (2: flow at twice the detail)")
    ap.add_argument("--ensemble", action="store_true", help="RIFE: average with the reversed pass")
    ap.add_argument("--weights", type=Path, default=None, help="RIFE: a fine-tuned state dict (finetune.py)")
    ap.add_argument("--t", type=float, default=0.5, help="heldout: the time of the hidden drawing")
    ap.add_argument("--t-json", type=Path, default=None, help="heldout: {j: t} per drawing, others at --t")
    args = ap.parse_args()
    device = torch.device("cuda")
    net = model(args.model, device, args.scale, args.ensemble)
    if args.weights:
        net.net.load_state_dict(torch.load(args.weights, map_location=device))
    n = len(list(args.frames.glob("f*.png"))) // 5
    lo, hi = map(int, args.pairs.split("-")) if args.pairs else (0, n - 1)
    drawing = {}

    def get(k: int) -> np.ndarray:
        k %= n
        if k not in drawing:
            drawing[k] = load(args.frames / f"f{5 * k:04d}.png")
        return drawing[k]

    if args.mode == "heldout":
        ts = {int(k): v for k, v in json.loads(args.t_json.read_text()).items()} if args.t_json else {}
        todo = [(j - 1, j + 1, ts.get(j, args.t), f"h{j:04d}.png") for j in range(lo, hi + 1)]
    else:
        todo = [(k, k + 1, i / args.step, f"p{k:03d}-{i:03d}.png") for k in range(lo, hi + 1)
                for i in range(1, args.step)]
    args.out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(8) as io:
        for s in range(0, len(todo), args.batch):
            chunk = todo[s:s + args.batch]
            frames = infer(net, [(get(a), get(b), t) for a, b, t, _ in chunk], device)
            list(io.map(lambda x: save(args.out / x[0][3], x[1]), zip(chunk, frames)))
            if len(drawing) > 64:
                drawing.clear()
    print(f"{args.model}: {len(todo)} frames in {args.out}", flush=True)


if __name__ == "__main__":
    main()
