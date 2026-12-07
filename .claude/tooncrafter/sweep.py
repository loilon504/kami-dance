"""Try ToonCrafter settings on pairs, the model loaded once: raw 16 frames per (setting, pair) and one contact sheet.

Each setting is name=key:value,key:value with keys ground (r/g/b), fs, cfg, steps, seed, prompt (text, '_' for
spaces, '~' for commas), margin (px at 2x round the union box), anchor (0: the pair's two drawings at frames 0 and 15, ToonCrafter's
own way; 1: drawings k-1, k, k+1, k+2 at frames 0, 5, 10, 15, so frames 6..9 are pair k at t = .2 .4 .6 .8), n (frames made, default 16; the pair's drawings at 0 and n - 1).

usage: python -I sweep.py <ToonCrafter dir> <frames 2x dir> <out dir> --pairs 108,109 <setting>...
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import toon  # noqa: E402


def parse(item: str) -> tuple[str, dict]:
    name, _, rest = item.partition("=")
    cfg = {"ground": (0.0, 255.0, 0.0), "fs": 10, "cfg": 7.5, "steps": 50, "seed": 123,
           "prompt": "an anime girl dancing", "margin": toon.MARGIN, "anchor": 0, "n": 16}
    for kv in filter(None, rest.split(",")):
        k, v = kv.split(":", 1)
        if k == "ground":
            cfg[k] = tuple(float(x) for x in v.split("/"))
        elif k == "prompt":
            cfg[k] = v.replace("_", " ").replace("~", ",")
        elif k == "cfg":
            cfg[k] = float(v)
        else:
            cfg[k] = int(v)
    return name, cfg


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("frames", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--pairs", required=True)
    ap.add_argument("settings", nargs="+")
    args = ap.parse_args()
    n = len(list(args.frames.glob("f*.png"))) // 5
    model = toon.Toon(args.root)
    rows = []
    for item in args.settings:
        name, c = parse(item)
        for k in [int(p) for p in args.pairs.split(",")]:
            toon.MARGIN, toon.KEY = c["margin"], c["ground"]
            if c["anchor"] == 1:
                ds = {5 * j: toon.load(args.frames / f"f{5 * ((k - 1 + j) % n):04d}.png") for j in range(4)}
            else:
                ds = {0: toon.load(args.frames / f"f{5 * k:04d}.png"),
                      15: toon.load(args.frames / f"f{5 * ((k + 1) % n):04d}.png")}
            m = toon.fit_all(list(ds.values()))
            canvases = {i: toon.to_canvas(d, m) for i, d in ds.items()}
            if c["anchor"] == 1:
                frames = model.run_anchored(canvases, c["prompt"], c["seed"], c["fs"], c["steps"], c["cfg"])
            elif c["n"] != 16:
                frames = model.run_anchored({0: canvases[0], c["n"] - 1: canvases[15]}, c["prompt"], c["seed"],
                                            c["fs"], c["steps"], c["cfg"], n=c["n"])
            else:
                frames = model.run(canvases[0], canvases[15], c["prompt"], c["seed"], c["fs"], c["steps"], c["cfg"])
            d = args.out / name / str(k)
            d.mkdir(parents=True, exist_ok=True)
            for i, f in enumerate(frames):
                toon.save(d / f"{i:02d}.png", f)
            rows.append((f"{name} {k}", frames, c["anchor"]))
            print(name, k, flush=True)
    # One sheet: a row per (setting, pair), every other frame, at a quarter.
    tw, th = toon.W // 4, toon.H // 4
    picks = {0: [0, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15], 1: [0, 3, 5, 6, 7, 8, 9, 10, 12, 15]}
    sheet = Image.new("RGB", (120 + tw * 11, th * len(rows)), (32, 34, 40))
    draw = ImageDraw.Draw(sheet)
    for r, (label, frames, anchor) in enumerate(rows):
        pick = list(range(len(frames))) if len(frames) <= 11 else picks[anchor]
        draw.text((4, r * th + 4), label, fill=(230, 230, 230))
        for j, i in enumerate(pick):
            im = Image.fromarray(np.rint(frames[i]).astype(np.uint8)).resize((tw, th), Image.LANCZOS)
            sheet.paste(im, (120 + j * tw, r * th))
    sheet.save(args.out / "sheet.png")


if __name__ == "__main__":
    main()
