"""What Ghostty was showing, each 60th of a second, around a moment of the dance: old and new runs side by side.

Reads two relay records (.claude/bench/native.sh, walking off so she stays at the right end of her picture),
decodes every picture Ghostty took and when, and samples the picture Ghostty had half a frame into each 60th of a
second, starting a few frames before drawing k.

Writes <out>-strip.png (rows: old, new; a green dot where the picture changed from the frame before) and
<out>.mp4 (both at 60 fps, then at quarter speed). Prints, per run, how many of the sampled 60ths showed a new picture
and the largest change between two 60ths (mean |difference|, 0-255) next to the median.

usage: python -I ghostty_strip.py <old run dir> <new run dir> <out prefix> <drawing k> [frames 24]
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
import evidence  # noqa: E402


def main() -> None:
    old_dir, new_dir, prefix, k = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], int(sys.argv[4])
    count = int(sys.argv[5]) if len(sys.argv) > 5 else 24
    phase = (5 * k - 4) / 60
    rows, report = [], {}
    for label, run in (("0.10.0", old_dir), ("new", new_dir)):
        meta = json.load(open(run / "smoke.bin.meta.json"))
        pics = evidence.pictures(run)
        t0 = evidence.record_time(meta["wall_start"], phase, 3, pics[-1][0] - 2)
        frames = [
            evidence.shown(evidence.on_ground(evidence.her(p), (32, 34, 40)))
            for p in evidence.at_times(pics, [t0 + (i + 0.5) / 60 for i in range(count)])
        ]
        arr = [np.asarray(f, np.int16) for f in frames]
        steps = [float(np.abs(a - b).mean()) for a, b in zip(arr[1:], arr)]
        changed = [True] + [s > 0.3 for s in steps]
        report[label] = {
            "new_pictures": int(sum(changed)),
            "of": count,
            "largest_step": round(max(steps), 2),
            "median_step": round(float(np.median(steps)), 2),
        }
        rows.append((label, frames, changed))
    tw, th = rows[0][1][0].size
    cols = min(count, 12)
    lines = (count + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 4) + 4, 2 * lines * (th + 18) + 8), (24, 24, 30))
    d = ImageDraw.Draw(sheet)
    for r, (label, frames, changed) in enumerate(rows):
        for i, (f, c) in enumerate(zip(frames, changed)):
            x = 4 + (i % cols) * (tw + 4)
            y = 4 + (r * lines + i // cols) * (th + 18)
            sheet.paste(f, (x, y + 16))
            d.text((x + 2, y + 2), f"{label} +{i * 1000 / 60:.0f}ms", fill=(230, 230, 160))
            if c:
                d.ellipse((x + tw - 12, y + 3, x + tw - 3, y + 12), fill=(40, 190, 90))
    sheet.save(f"{prefix}-strip.png")
    w = tw * 2 + 12
    w += w % 2
    h = th + 24 + (th % 2)
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                           "-r", "60", "-i", "-", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p",
                           f"{prefix}.mp4"], stdin=subprocess.PIPE)
    for slow in (1, 1, 4):
        for i in range(count):
            frame = Image.new("RGB", (w, h), (24, 24, 30))
            fd = ImageDraw.Draw(frame)
            for c, (label, frames, _) in enumerate(rows):
                frame.paste(frames[i], (4 + c * (tw + 4), 22))
                fd.text((6 + c * (tw + 4), 4), f"{label}  {'1/4 speed' if slow > 1 else '60 fps'}", fill=(230, 230, 160))
            for _ in range(slow):
                ff.stdin.write(frame.tobytes())
    ff.stdin.close()
    ff.wait()
    print(json.dumps(report))


if __name__ == "__main__":
    main()
