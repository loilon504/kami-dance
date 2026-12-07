"""Side-by-side preview of the dance around some drawings: the shipped frames and each variant (a dir of replacement
frames f{n}.png, falling back to the shipped ones), on a dark ground, at 60 fps and at a quarter speed, as an mp4.

usage: python -I preview.py <ffmpeg> <frames 2x dir> <out.mp4> --from 105 --to 112 [--slow 4] [--base-label shipped]
         <label=dir>...
"""
from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

GROUND = np.array([36, 30, 30], np.float32)  # BGR, a dark terminal


def frame(path: Path) -> np.ndarray:
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED).astype(np.float32)
    a = im[..., 3:4] / 255
    return np.clip(np.rint(im[..., :3] * a + GROUND * (1 - a)), 0, 255).astype(np.uint8)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("ffmpeg")
    ap.add_argument("frames", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--from", dest="lo", type=int, required=True)
    ap.add_argument("--to", dest="hi", type=int, required=True)
    ap.add_argument("--slow", type=int, default=4, help="1: only the 60 fps pass")
    ap.add_argument("--crf", default="16")
    ap.add_argument("--slow-only", action="store_true", help="only the slowed pass")
    ap.add_argument("--base-label", default="shipped (RIFE)", help="the first column's label (the frames dir)")
    ap.add_argument("variants", nargs="*")
    args = ap.parse_args()
    cols = [(args.base_label, None)] + [(v.split("=", 1)[0], Path(v.split("=", 1)[1])) for v in args.variants]
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        out_i = 0
        seq = list(range(5 * args.lo, 5 * args.hi + 1))
        total = len(list(args.frames.glob("f*.png")))  # --to past the last drawing wraps round the loop
        for speed in ((args.slow,) if args.slow_only else (1, args.slow) if args.slow > 1 else (1,)):
            for f in seq:
                tiles = []
                for label, d in cols:
                    name = f"f{f % total:04d}.png"
                    p = d / name if d is not None and (d / name).exists() else args.frames / name
                    tile = frame(p)
                    cv2.putText(tile, label, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (230, 230, 230), 1, cv2.LINE_AA)
                    cv2.putText(tile, f"f{f % total}" + (f"  x1/{speed}" if speed > 1 else "  60 fps"), (6, 376),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1, cv2.LINE_AA)
                    tiles.append(tile)
                im = np.concatenate(tiles, axis=1)
                for _ in range(speed):
                    cv2.imwrite(str(t / f"{out_i:06d}.png"), np.clip(im, 0, 255).astype(np.uint8))
                    out_i += 1
        subprocess.run([args.ffmpeg, "-y", "-loglevel", "error", "-framerate", "60", "-i", str(t / "%06d.png"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", args.crf, str(args.out)], check=True)
    print(args.out, out_i, "frames")


if __name__ == "__main__":
    main()
