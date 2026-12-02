"""Side-by-side video of frame sets, each a column with its label, played at 60 fps (and slowed if asked).

usage: python -I compare.py <out.mp4> <from drawing> <to drawing> [--slow N] [--loops N] <label=dir> ...
  plays frames 5*from .. 5*to of every dir side by side on a dark ground, each frame shown N times with --slow N
"""
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

GROUND = np.array([40, 34, 32], np.float32)  # BGR, the terminal's dark ground


def main() -> None:
    args = sys.argv[1:]
    out, lo, hi = args[0], int(args[1]), int(args[2])
    slow = int(args[args.index("--slow") + 1]) if "--slow" in args else 1
    loops = int(args[args.index("--loops") + 1]) if "--loops" in args else 1
    sets = [a.split("=", 1) for a in args[3:] if "=" in a]
    first = cv2.imread(str(Path(sets[0][1]) / "f0000.png"), cv2.IMREAD_UNCHANGED)
    h, w = first.shape[:2]
    if w < 300:
        w, h = w * 2, h * 2
    pad = 24
    W, H = len(sets) * w, h + pad
    W += W % 2
    ff = subprocess.Popen(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "60",
         "-i", "-", "-c:v", "libx264", "-crf", "12", "-preset", "slow", "-pix_fmt", "yuv420p", out],
        stdin=subprocess.PIPE,
    )
    lists = [sorted(Path(d).glob("f*.png")) for _, d in sets]
    for _ in range(loops):
        for j in range(5 * lo, 5 * hi + 1):
            canvas = np.zeros((H, W, 3), np.float32) + GROUND
            for c, (label, d) in enumerate(sets):
                files = lists[c]
                im = cv2.imread(str(files[j % len(files)]), cv2.IMREAD_UNCHANGED).astype(np.float32)
                if im.shape[1] != w:
                    im = cv2.resize(im, (w, h), interpolation=cv2.INTER_LANCZOS4)
                a = im[..., 3:4] / 255
                canvas[pad:, c * w:(c + 1) * w] = im[..., :3] * a + GROUND * (1 - a)
            canvas = np.clip(canvas, 0, 255).astype(np.uint8)
            for c, (label, d) in enumerate(sets):
                cv2.putText(canvas, f"{label}  d{j // 5}.{j % 5}", (c * w + 6, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                            (230, 230, 230), 1, cv2.LINE_AA)
            frame = canvas.tobytes()
            for _ in range(slow):
                ff.stdin.write(frame)
    ff.stdin.close()
    ff.wait()


if __name__ == "__main__":
    main()
