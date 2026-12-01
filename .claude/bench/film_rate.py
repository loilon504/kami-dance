"""How often her picture really changes on screen, from a film of the terminal window (film.sh).

Finds the box where the film changes over time (she is the only thing moving), then counts the film frames in which
that box differs from the frame before: on screen, new drawings a second. The film is grabbed at 60 a second, so 60
is the most it can tell.

usage: python -I film_rate.py <film dir>   (prints JSON; writes <film dir>/box.json)
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np


def frames(path: Path, w: int, h: int, crop: str | None = None):
    vf = ["-vf", f"crop={crop},format=gray"] if crop else ["-vf", "format=gray"]
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(path), *vf, "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    size = w * h
    while True:
        buf = proc.stdout.read(size)
        if len(buf) < size:
            break
        yield np.frombuffer(buf, np.uint8).reshape(h, w)
    proc.wait()


def main() -> None:
    out = Path(sys.argv[1])
    film = out / "film.mkv"
    probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                                "stream=width,height", "-of", "json", str(film)]))["streams"][0]
    w, h = probe["width"], probe["height"]
    lo, hi = None, None
    for i, f in enumerate(frames(film, w, h)):
        if i % 6:
            continue
        f = f.astype(np.int16)
        lo = f if lo is None else np.minimum(lo, f)
        hi = f if hi is None else np.maximum(hi, f)
    moving = (hi - lo) > 24
    # The mouse pointer and the input caret blink too; she is the biggest moving blob: take rows and columns
    # where many pixels move.
    rows = np.where(moving.sum(axis=1) > 8)[0]
    cols = np.where(moving.sum(axis=0) > 8)[0]
    y0, y1, x0, x1 = int(rows.min()), int(rows.max()) + 1, int(cols.min()), int(cols.max()) + 1
    box = {"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}
    (out / "box.json").write_text(json.dumps(box))
    changed, prev, n = [], None, 0
    for f in frames(film, box["w"], box["h"], f"{box['w']}:{box['h']}:{x0}:{y0}"):
        f = f.astype(np.int16)
        if prev is not None:
            changed.append(float(np.abs(f - prev).mean()) > 0.05)
        prev = f
        n += 1
    seconds = n / 60
    per_second = [sum(changed[s * 60 : (s + 1) * 60]) for s in range(int(seconds))]
    print(json.dumps({"box": box, "film_frames": n, "seconds": round(seconds, 2),
                      "changes_per_second": round(sum(changed) / seconds, 2),
                      "per_second_min": min(per_second), "per_second_max": max(per_second)}))


if __name__ == "__main__":
    main()
