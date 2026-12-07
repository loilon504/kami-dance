"""Fine-tune RIFE 4.6 (PyTorch, vs-rife's net) on the dance's own drawings, judged by block cross-validation.

Training examples are the drawings themselves: drawing j as the frame between drawings j - a and j + b at
t = a / (a + b), for (a, b) in GAPS, both grounds (vfi.py's two-ground matting), flipped and time-reversed at random.
Loss: Laplacian-pyramid L1, as RIFE's own training, plus --vgg times VGG LPIPS on a grey ground (against the blur
L1 alone teaches with so few examples; the judge is AlexNet LPIPS). --gaps 1:1,1:2 limits the examples.

--fold f of --folds K: drawings of block f (contiguous, K blocks over the loop) are never seen, as target or input,
with MARGIN drawings either side; at every checkpoint the block's held-out guesses (drawings j - 1 and j + 1 at
t = .5) are written to <out>/<step>/h{j:04d}.png for heldout_lpips.py, and an L1 on VAL random training examples (not
the block) is logged to pick a checkpoint without looking at the block. --fold -1 trains on every drawing (the
weights the pipeline would use) and writes no held-out.

usage: CUDA_VISIBLE_DEVICES=2 python -I finetune.py <frames 2x dir> <out dir> --fold 0 [--folds 4] [--steps 3000]
         [--lr 2e-5] [--batch 8] [--checkpoints 0,500,1000,2000,3000] [--gaps 1:1] [--vgg 1]
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vfi  # noqa: E402

GAPS = [(1, 1), (1, 2), (2, 1), (2, 2), (1, 3), (3, 1)]
MARGIN = 3
VAL = 64


def laplacian(x: torch.Tensor, levels: int = 5) -> list[torch.Tensor]:
    out = []
    for _ in range(levels - 1):
        down = F.avg_pool2d(x, 2)
        out.append(x - F.interpolate(down, size=x.shape[-2:], mode="bilinear", align_corners=False))
        x = down
    out.append(x)
    return out


def lap_l1(a: torch.Tensor, b: torch.Tensor) -> torch.Tensor:
    return sum(((x - y).abs().mean() * (2 ** i)) for i, (x, y) in enumerate(zip(laplacian(a), laplacian(b))))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("frames", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--fold", type=int, required=True)
    ap.add_argument("--folds", type=int, default=4)
    ap.add_argument("--steps", type=int, default=3000)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--checkpoints", default="0,500,1000,2000,3000")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--gaps", default=None, help="a:b,... (default all of GAPS)")
    ap.add_argument("--vgg", type=float, default=0.0)
    args = ap.parse_args()
    gaps = [tuple(int(x) for x in g.split(":")) for g in args.gaps.split(",")] if args.gaps else GAPS
    perceptual = None
    if args.vgg:
        import lpips
        perceptual = lpips.LPIPS(net="vgg", verbose=False).cuda().eval()
        for q in perceptual.parameters():
            q.requires_grad_(False)
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    device = torch.device("cuda")
    n = len(list(args.frames.glob("f*.png"))) // 5
    drawings = [vfi.load(args.frames / f"f{5 * k:04d}.png") for k in range(n)]
    h, w = drawings[0].shape[:2]
    ground = torch.from_numpy(np.stack([np.stack(vfi.grounds(d)) for d in drawings])).float() / 255  # n 2 h w 3
    ground = ground.permute(0, 1, 4, 2, 3).contiguous().to(device)  # n 2 3 h w
    if args.fold >= 0:
        lo, hi = round(n * args.fold / args.folds), round(n * (args.fold + 1) / args.folds)
        test = list(range(lo, hi))
        banned = {k % n for k in range(lo - MARGIN, hi + MARGIN)}
    else:
        test, banned = [], set()
    examples = [((j - a) % n, j, (j + b) % n, a / (a + b)) for j in range(n) for a, b in gaps]
    examples = [e for e in examples if not banned & set(e[:3])]
    random.shuffle(examples)
    val, train = examples[:VAL], examples[VAL:]
    net = vfi.Rife("4.6", device)
    pw, ph = math.ceil(w / 32) * 32, math.ceil(h / 32) * 32
    opt = torch.optim.AdamW(net.net.parameters(), lr=args.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: 0.5 * (1 + math.cos(math.pi * min(s, args.steps) / args.steps)))
    checkpoints = {int(c) for c in args.checkpoints.split(",")}
    args.out.mkdir(parents=True, exist_ok=True)
    log = []

    def batch(exs: list[tuple], augment: bool) -> tuple[torch.Tensor, ...]:
        x0, x1, y, ts = [], [], [], []
        for i0, j, i1, t in exs:
            g = random.randrange(2) if augment else 0
            for gg in ((g,) if augment else (0, 1)):
                a, b, c, tt = ground[i0, gg], ground[i1, gg], ground[j, gg], t
                if augment and random.random() < 0.5:
                    a, b, tt = b, a, 1 - t
                if augment and random.random() < 0.5:
                    a, b, c = a.flip(-1), b.flip(-1), c.flip(-1)
                x0.append(a); x1.append(b); y.append(c); ts.append(tt)
        pad = lambda v: F.pad(torch.stack(v), (0, pw - w, 0, ph - h))
        return pad(x0), pad(x1), pad(y), torch.tensor(ts, dtype=torch.float, device=device)

    def evaluate(step: int) -> None:
        net.net.eval()
        with torch.no_grad():
            losses = []
            for s in range(0, len(val), 16):
                x0, x1, y, ts = batch(val[s:s + 16], False)
                losses.append(float(lap_l1(net(x0, x1, ts)[..., :h, :w], y[..., :h, :w])))
        row = {"step": step, "val": round(sum(losses) / len(losses), 5)}
        if perceptual is not None:
            with torch.no_grad():
                vl = []
                for s in range(0, len(val), 16):
                    x0, x1, y, ts = batch(val[s:s + 16], False)
                    vl.append(float(perceptual(net(x0, x1, ts)[..., :h, :w] * 2 - 1, y[..., :h, :w] * 2 - 1).mean()))
            row["val_vgg"] = round(sum(vl) / len(vl), 5)
        if test:
            d = args.out / str(step)
            d.mkdir(exist_ok=True)
            for s in range(0, len(test), 16):
                js = test[s:s + 16]
                frames = vfi.infer(net, [(drawings[(j - 1) % n], drawings[(j + 1) % n], 0.5) for j in js], device)
                for j, f in zip(js, frames):
                    vfi.save(d / f"h{j:04d}.png", f)
        else:
            torch.save(net.net.state_dict(), args.out / f"rife46-ft-{step}.pt")
        log.append(row)
        print(json.dumps(row), flush=True)
        net.net.train()

    net.net.train()
    for step in range(args.steps + 1):
        if step in checkpoints:
            evaluate(step)
        if step == args.steps:
            break
        x0, x1, y, ts = batch(random.sample(train, args.batch), True)
        pred = net(x0, x1, ts)[..., :h, :w]
        loss = lap_l1(pred, y[..., :h, :w])
        if perceptual is not None:
            loss = loss + args.vgg * perceptual(pred * 2 - 1, y[..., :h, :w] * 2 - 1).mean()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.net.parameters(), 1.0)
        opt.step()
        sched.step()
    (args.out / "log.json").write_text(json.dumps({"fold": args.fold, "test": test, "train": len(train), "log": log}))


if __name__ == "__main__":
    main()
