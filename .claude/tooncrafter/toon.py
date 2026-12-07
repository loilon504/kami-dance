"""Four in-betweens of a pair of drawings with ToonCrafter, on a key ground, keyed back to clear-ground RGBA.

For pair k (drawing k at frame 5k, k + 1 at 5k + 5 of a 2x frame dir, the last pair wrapping to 0):
  1. both drawings' union box (plus MARGIN) is scaled to fit 512 x 320 and laid on the KEY colour;
  2. ToonCrafter makes 16 frames, t = i / 15: frames 3, 6, 9, 12 are t = .2 .4 .6 .8 (frames 0 and 15 are its own
     drawing of the two inputs, kept for the round-trip check of the key);
  3. each is keyed (key.py) and mapped back to the 336 x 384 frame.
Writes <out>/<k>/raw/{00..15}.png (the 512 x 320 output), <out>/<k>/f{5k+i}.png (i = 1..4, RGBA 2x), and
<out>/<k>/rt{0,15}.png (frames 0 and 15 keyed back, for the round trip), <out>/<k>/meta.json.

usage: python -I toon.py <ToonCrafter dir> <frames 2x dir> <out dir> --pairs 107,108 [--seed 123] [--fs 10]
         [--steps 50] [--cfg 7.5] [--prompt "..."] [--times 3,6,9,12] [--tag name]
Run with CUDA_VISIBLE_DEVICES set to the GPU to use.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import key  # noqa: E402

W, H = 512, 320
MARGIN = 16  # px at 2x around the union box
KEY = key.KEY


def load(path: Path) -> np.ndarray:
    return cv2.cvtColor(cv2.imread(str(path), cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA).astype(np.float32)


def save(path: Path, im: np.ndarray) -> None:
    out = np.rint(np.clip(im, 0, 255)).astype(np.uint8)
    code = cv2.COLOR_RGBA2BGRA if out.shape[2] == 4 else cv2.COLOR_RGB2BGR
    cv2.imwrite(str(path), cv2.cvtColor(out, code))


def fit(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """2x3 affine from the 2x frame to the 512 x 320 canvas: the union box of both, MARGIN round, centred."""
    ys, xs = np.nonzero((a[..., 3] > 0) | (b[..., 3] > 0))
    fh, fw = a.shape[:2]
    x0, x1 = max(0, xs.min() - MARGIN), min(fw, xs.max() + 1 + MARGIN)
    y0, y1 = max(0, ys.min() - MARGIN), min(fh, ys.max() + 1 + MARGIN)
    s = min(W / (x1 - x0), H / (y1 - y0))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return np.array([[s, 0, W / 2 - s * cx], [0, s, H / 2 - s * cy]], np.float64)


def fit_all(ims: list) -> np.ndarray:
    """fit() over the union of any number of drawings."""
    union = np.zeros_like(ims[0])
    union[..., 3] = np.max([im[..., 3] for im in ims], axis=0)
    return fit(union, union)


def premult(im: np.ndarray) -> np.ndarray:
    return np.concatenate([im[..., :3] * im[..., 3:4] / 255, im[..., 3:4]], axis=2)


def unpremult(pm: np.ndarray) -> np.ndarray:
    a = pm[..., 3:4] / 255
    rgb = np.where(a > 1 / 255, pm[..., :3] / np.maximum(a, 1e-6), 0)
    return np.concatenate([np.clip(rgb, 0, 255), np.clip(pm[..., 3:4], 0, 255)], axis=2)


def to_canvas(im: np.ndarray, m: np.ndarray) -> np.ndarray:
    """Her RGBA laid on the key ground in the canvas, RGB."""
    interp = cv2.INTER_AREA if m[0, 0] < 1 else cv2.INTER_LANCZOS4
    if m[0, 0] < 1:  # INTER_AREA does not warp: scale first, then shift
        small = cv2.resize(premult(im), None, fx=m[0, 0], fy=m[1, 1], interpolation=cv2.INTER_AREA)
        shift = np.array([[1, 0, m[0, 2]], [0, 1, m[1, 2]]], np.float64)
        pm = cv2.warpAffine(small, shift, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    else:
        pm = cv2.warpAffine(premult(im), m, (W, H), flags=interp, borderMode=cv2.BORDER_CONSTANT)
    a = np.clip(pm[..., 3:4], 0, 255) / 255
    return np.clip(pm[..., :3] + (1 - a) * np.array(KEY, np.float32), 0, 255)


def to_frame(rgba: np.ndarray, m: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """A keyed canvas RGBA back to the 2x frame."""
    inv = cv2.invertAffineTransform(m)
    pm = cv2.warpAffine(premult(rgba), inv, size, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
    out = unpremult(pm)
    out[out[..., 3] < 4] = 0
    return out


class Toon:
    def __init__(self, root: Path):
        import torch
        from omegaconf import OmegaConf

        sys.path.insert(0, str(root))
        sys.path.insert(0, str(root / "scripts" / "evaluation"))
        import inference  # ToonCrafter's own
        from utils.utils import instantiate_from_config

        self.torch, self.inference = torch, inference
        config = OmegaConf.load(root / "configs" / "inference_512_v1.0.yaml")
        mc = config.pop("model", OmegaConf.create())
        mc["params"]["unet_config"]["params"]["use_checkpoint"] = False
        model = instantiate_from_config(mc).cuda(0)
        model.perframe_ae = True
        model = inference.load_model_checkpoint(model, str(root / "checkpoints/tooncrafter_512_interp_v1/model.ckpt"))
        self.model = model.eval()

    def run(self, a_rgb: np.ndarray, b_rgb: np.ndarray, prompt: str, seed: int, fs: int, steps: int,
            cfg: float) -> np.ndarray:
        """16 frames, uint8-range float RGB, (16, H, W, 3)."""
        torch, model = self.torch, self.model
        from pytorch_lightning import seed_everything

        def tensor(rgb):
            return torch.from_numpy(rgb / 127.5 - 1).permute(2, 0, 1).float()  # c h w in [-1, 1]

        ta, tb = tensor(a_rgb), tensor(b_rgb)
        video = torch.stack([ta] * 8 + [tb] * 8, dim=1)[None].cuda()  # b c t h w
        seed_everything(seed)
        noise_shape = [1, model.model.diffusion_model.out_channels, 16, H // 8, W // 8]
        with torch.no_grad(), torch.cuda.amp.autocast():
            out = self.inference.image_guided_synthesis(
                model, [prompt], video, noise_shape, 1, steps, 1.0, cfg, None, fs, True, False, False, True,
                "uniform_trailing", 0.7)
        v = out[0, 0].float().clamp(-1, 1)  # c t h w
        return ((v + 1) * 127.5).permute(1, 2, 3, 0).cpu().numpy()

    def run_anchored(self, anchors: dict, prompt: str, seed: int, fs: int, steps: int, cfg: float,
                     midfix: bool = True, n: int = 16, init: np.ndarray | None = None,
                     strength: float = 1.0) -> np.ndarray:
        """n frames with drawings pinned at some of them ({frame: rgb}, 0 and n - 1 among them), not only the ends.

        ToonCrafter's interp mode puts the first and last frames' latents in the U-Net's concat input and zeros
        between; here every anchor's latent is put at its frame. The decoder's reference stays the first and last.
        midfix: ToonCrafter's own re-decode of frames 7 and 8 without frames 1 and 14 (as image_guided_synthesis);
        16 frames only. n: frames made (the model was trained on 16: other lengths give noise).
        init, strength (SDEdit): start from init's frames ((n, H, W, 3) RGB, e.g. RIFE's), noised to the step a
        `strength` of the way up the schedule, and run only the rest: 1 is plain ToonCrafter, lower keeps more of
        init's shapes and path while the model redraws what it cannot believe (a dissolve, a cut).
        """
        torch, model, inf = self.torch, self.model, self.inference
        from lvdm.models.samplers.ddim import DDIMSampler
        from pytorch_lightning import seed_everything

        idx = sorted(anchors)
        assert idx[0] == 0 and idx[-1] == n - 1, idx

        def tensor(rgb):
            return torch.from_numpy(rgb / 127.5 - 1).permute(2, 0, 1).float()

        video = torch.stack([tensor(anchors[min(idx, key=lambda i: abs(i - t))]) for t in range(n)], 1)[None]
        video = video.cuda()
        seed_everything(seed)
        noise_shape = [1, model.model.diffusion_model.out_channels, n, H // 8, W // 8]
        with torch.no_grad(), torch.cuda.amp.autocast():
            img = video[:, :, 0]
            img_emb = model.image_proj_model(model.embedder(img))
            cond = {"c_crossattn": [torch.cat([model.get_learned_conditioning([prompt]), img_emb], dim=1)]}
            z, hs = inf.get_latent_z_with_hidden_states(model, video)
            cat = torch.zeros_like(z)
            for i in idx:
                cat[:, :, i] = z[:, :, i]
            cond["c_concat"] = [cat]
            uc_img = model.image_proj_model(model.embedder(torch.zeros_like(img)))
            uc = {"c_crossattn": [torch.cat([model.get_learned_conditioning([""]), uc_img], dim=1)], "c_concat": [cat]}
            fs_t = torch.tensor([fs], dtype=torch.long, device=model.device)
            sampler = DDIMSampler(model)
            extra = {}
            if init is not None and strength < 1:
                sampler.make_schedule(ddim_num_steps=steps, ddim_discretize="uniform_trailing", ddim_eta=1.0,
                                      verbose=False)
                m = max(2, round(strength * steps) + 1)  # ddim_sampling runs ddim_timesteps[:m - 1]
                t0 = int(sampler.ddim_timesteps[m - 2])
                vi = torch.stack([tensor(f) for f in init], 1)[None].cuda()
                z0 = inf.get_latent_z(model, vi)
                ts = torch.full((1,), t0, device=model.device, dtype=torch.long)
                extra = {"x_T": model.q_sample(z0, ts, noise=torch.randn_like(z0)), "timesteps": m}
            samples, _ = sampler.sample(
                S=steps, conditioning=cond, batch_size=1, shape=noise_shape[1:], verbose=False,
                unconditional_guidance_scale=cfg, unconditional_conditioning=uc, eta=1.0, cfg_img=None, mask=None,
                x0=None, fs=fs_t, timestep_spacing="uniform_trailing", guidance_rescale=0.7,
                unconditional_conditioning_img_nonetext=None, **extra)
            imgs = model.decode_first_stage(samples, ref_context=hs)
            if midfix and n == 16:
                keep = [i for i in range(16) if i not in (1, 14)]
                mid = model.decode_first_stage(samples[:, :, keep], ref_context=hs)
                imgs[:, :, 7:9] = mid[:, :, 6:8]
        v = imgs[0].float().clamp(-1, 1)
        return ((v + 1) * 127.5).permute(1, 2, 3, 0).cpu().numpy()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("frames", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--seed", type=int, default=123)
    ap.add_argument("--fs", type=int, default=24)
    ap.add_argument("--steps", type=int, default=50)
    ap.add_argument("--cfg", type=float, default=3.0)
    ap.add_argument("--prompt", default="an anime girl dancing")
    ap.add_argument("--times", default="3,6,9,12")
    ap.add_argument("--init", type=Path, default=None,
                    help="dir of <k>/{00..15}.png (rife16.py) to start from, SDEdit; with --strength")
    ap.add_argument("--strength", type=float, default=1.0)
    ap.add_argument("--heldout", action="store_true",
                    help="pair k is drawing k-1 -> k+1 (drawing k hidden); writes h{k}.png at each of --times")
    args = ap.parse_args()
    total = len(list(args.frames.glob("f*.png")))
    n = total // 5
    times = [int(t) for t in args.times.split(",")]
    toon = Toon(args.root)
    for k in [int(p) for p in args.pairs.split(",")]:
        ka, kb = ((k - 1) % n, (k + 1) % n) if args.heldout else (k, (k + 1) % n)
        a, b = load(args.frames / f"f{5 * ka:04d}.png"), load(args.frames / f"f{5 * kb:04d}.png")
        m = fit(a, b)
        ca, cb = to_canvas(a, m), to_canvas(b, m)
        start = time.time()
        if args.init is not None:
            init = np.stack([to_canvas(load(args.init / str(k) / f"{i:02d}.png"), m) for i in range(16)])
            frames = toon.run_anchored({0: ca, 15: cb}, args.prompt, args.seed, args.fs, args.steps, args.cfg,
                                       init=init, strength=args.strength)
        else:
            frames = toon.run(ca, cb, args.prompt, args.seed, args.fs, args.steps, args.cfg)
        secs = time.time() - start
        d = args.out / str(k)
        (d / "raw").mkdir(parents=True, exist_ok=True)
        save(d / "raw" / "in-a.png", ca)
        save(d / "raw" / "in-b.png", cb)
        for i, f in enumerate(frames):
            save(d / "raw" / f"{i:02d}.png", f)
        size = (a.shape[1], a.shape[0])
        for name, i in [("rt0", 0), ("rt15", 15)]:
            save(d / f"{name}.png", to_frame(key.key(frames[i]), m, size))
        for j, i in enumerate(times):
            name = f"h{k:04d}-{i:02d}.png" if args.heldout else f"f{5 * k + j + 1:04d}.png"
            save(d / name, to_frame(key.key(frames[i]), m, size))
        meta = {"pair": k, "from": ka, "to": kb, "affine": m.tolist(), "seed": args.seed, "fs": args.fs,
                "steps": args.steps, "cfg": args.cfg, "prompt": args.prompt, "times": times, "seconds": round(secs, 1),
                "init": str(args.init) if args.init else None, "strength": args.strength}
        (d / "meta.json").write_text(json.dumps(meta))
        print(json.dumps(meta), flush=True)


if __name__ == "__main__":
    main()
