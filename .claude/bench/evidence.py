"""Pictures that show the change: smoothness from what Ghostty was sent, sharpness from what Ghostty drew.

smooth.png  12 frames a 60th of a second apart, the picture Ghostty had at each (relay records of the native runs),
            old above new; a mark on each frame whose drawing differs from the frame before.
sharp.png   her, as Ghostty drew her at height 12 (films of the XWayland runs), old and new in the same pose, whole
            and her face enlarged 3x without smoothing; with each one's edge strength (Tenengrad).
smooth.mp4  the two side by side at 60 frames a second, from what Ghostty was sent.
Prints the numbers as JSON.

usage: python -I evidence.py <old native dir> <new native dir> <old film dir> <new film dir> <out dir> <drawings k,...>
"""
import base64
import io
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

DISPLAY_H = 300  # her height on screen at size 12: 12 rows of 25 pixels in this Ghostty


def pictures(run: Path) -> list[tuple[float, Image.Image]]:
    """Every picture in a record, with the time its first chunk was taken."""
    data = open(run / "smoke.bin", "rb").read()
    at, buf, marks = 0, bytearray(), []
    while at + 12 <= len(data):
        t, n = struct.unpack_from("<dI", data, at)
        marks.append((len(buf), t))
        buf += data[at + 12 : at + 12 + n]
        at += 12 + n
    out, cur, i, t_cur = [], None, 0, 0.0
    for m in re.finditer(rb"\x1b_G([^;\x1b]*);([^\x1b]*)\x1b\\", bytes(buf)):
        while i < len(marks) and marks[i][0] <= m.start():
            t_cur = marks[i][1]
            i += 1
        keys = m.group(1).split(b",")
        if any(k.startswith(b"a=") for k in keys):
            cur = [t_cur, []]
        if cur is None:
            continue
        cur[1].append(m.group(2))
        if b"m=0" in keys or not any(k.startswith(b"m=") for k in keys):
            png = base64.b64decode(b"".join(cur[1]))
            if png[:4] == b"\x89PNG":
                out.append((cur[0], Image.open(io.BytesIO(png)).convert("RGBA")))
            cur = None
    return out


def her(picture: Image.Image) -> Image.Image:
    """She stands at the right end (walking off): the picture's last her-width columns, her rows."""
    scale = 2 if picture.height > 300 else 1
    w = 168 * scale + 2
    return picture.crop((picture.width - w, 0, picture.width, picture.height))


def on_ground(im: Image.Image, ground=(250, 250, 250)) -> Image.Image:
    bg = Image.new("RGBA", im.size, ground + (255,))
    bg.alpha_composite(im)
    return bg.convert("RGB")


def shown(im: Image.Image) -> Image.Image:
    """As the terminal sizes her: to DISPLAY_H tall, smoothly."""
    return im.resize((round(im.width * DISPLAY_H / im.height), DISPLAY_H), Image.BILINEAR)


def at_times(pics: list[tuple[float, Image.Image]], times: list[float]) -> list[Image.Image]:
    out = []
    for t in times:
        before = [p for tp, p in pics if tp <= t]
        out.append(before[-1] if before else pics[0][1])
    return out


CYCLE = 2090 / 60  # the dance's length in seconds, the same at 12 and 60 a second


def record_time(start: float, phase: float, lo: float, hi: float) -> float | None:
    """The time into a record (its wall clock start `start`) when the dance is at `phase`, between lo and hi."""
    t = (phase - start) % CYCLE
    while t < lo:
        t += CYCLE
    return t if t <= hi else None


def smooth(old: list, new: list, starts: tuple[float, float], phase: float, out: Path) -> dict:
    rows, counts = [], {}
    for label, pics, start in (("0.9.0 (cu)", old, starts[0]), ("moi", new, starts[1])):
        t0 = record_time(start, phase, 3, pics[-1][0] - 1)
        # Half a frame into each 60th, so each sample falls between two pictures, not on one.
        times = [t0 + (k + 0.5) / 60 for k in range(12)]
        frames = [shown(on_ground(her(p))) for p in at_times(pics, times)]
        changed = [True] + [np.abs(np.asarray(a, np.int16) - np.asarray(b, np.int16)).mean() > 0.5 for a, b in zip(frames[1:], frames)]
        counts[label] = int(sum(changed))
        rows.append((label, frames, changed))
    tw, th = rows[0][1][0].width, DISPLAY_H
    sheet = Image.new("RGB", (12 * (tw + 6) + 6, 2 * (th + 34) + 10), (40, 40, 48))
    d = ImageDraw.Draw(sheet)
    for r, (label, frames, changed) in enumerate(rows):
        y = 10 + r * (th + 34)
        d.text((8, y - 2), f"{label}: {sum(changed)} hinh khac nhau trong 12 khung (0,2 giay)", fill=(255, 230, 120))
        for k, (f, c) in enumerate(zip(frames, changed)):
            x = 6 + k * (tw + 6)
            sheet.paste(f, (x, y + 14))
            d.text((x + 3, y + 16), f"+{k * 1000 / 60:.0f}ms", fill=(90, 90, 90))
            if c:
                d.ellipse((x + tw - 16, y + 18, x + tw - 6, y + 28), fill=(40, 180, 90))
    sheet.save(out / "smooth.png")
    return counts


def video(old: list, new: list, starts: tuple[float, float], phase: float, out: Path, seconds: float = 6.0) -> None:
    ta = record_time(starts[0], phase - 1, 3, old[-1][0] - seconds)
    tb = record_time(starts[1], phase - 1, 3, new[-1][0] - seconds)
    a = at_times(old, [ta + (k + 0.5) / 60 for k in range(int(seconds * 60))])
    b = at_times(new, [tb + (k + 0.5) / 60 for k in range(int(seconds * 60))])
    w = shown(on_ground(her(a[0]))).width
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{2 * w + 20}x{DISPLAY_H + 30}",
                             "-r", "60", "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(out / "smooth.mp4")],
                            stdin=subprocess.PIPE)
    for pa, pb in zip(a, b):
        frame = Image.new("RGB", (2 * w + 20, DISPLAY_H + 30), (40, 40, 48))
        d = ImageDraw.Draw(frame)
        d.text((8, 6), "0.9.0: 12 hinh/giay", fill=(255, 230, 120))
        d.text((w + 28, 6), "moi: 60 hinh/giay, net 2x", fill=(255, 230, 120))
        frame.paste(shown(on_ground(her(pa))), (5, 25))
        frame.paste(shown(on_ground(her(pb))), (w + 15, 25))
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    proc.wait()


REGION = {"x": 900, "y": 430, "w": 360, "h": 285}  # right of the words, above the last line: where she stands


def film_frames(film_dir: Path, every: int = 2):
    box = REGION
    w, h = box["w"], box["h"]
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(film_dir / "film.mkv"), "-vf",
                             f"crop={w}:{h}:{box['x']}:{box['y']}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    i = 0
    while True:
        raw = proc.stdout.read(w * h * 3)
        if len(raw) < w * h * 3:
            break
        if i % every == 0:
            yield np.frombuffer(raw, np.uint8).reshape(h, w, 3)
        i += 1
    proc.wait()


def tight(frame: np.ndarray, ground: np.ndarray) -> tuple[int, int, int, int]:
    mask = np.abs(frame.astype(np.int16) - ground).sum(axis=2) > 30
    ys, xs = np.where(mask)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def tenengrad(img: np.ndarray, mask: np.ndarray) -> float:
    g = img.astype(np.float32).mean(axis=2)
    gx = g[1:-1, 2:] - g[1:-1, :-2]
    gy = g[2:, 1:-1] - g[:-2, 1:-1]
    m = mask[1:-1, 1:-1]
    return float(((gx ** 2 + gy ** 2)[m]).mean())


def sharp(old_film: Path, new_film: Path, out: Path) -> dict:
    """Pairs a few of the old film's frames with the new film's frame most like each, and compares them."""
    old_frames = list(film_frames(old_film, 3))
    new_frames = list(film_frames(new_film, 1))
    ground = np.array([250, 250, 250], np.int16)
    def sig(c: np.ndarray) -> np.ndarray:
        mask = (np.abs(c.astype(np.int16) - ground).sum(axis=2) > 30).astype(np.uint8) * 255
        return np.asarray(Image.fromarray(mask).resize((40, 72), Image.BILINEAR), np.float32)

    def crop_her(f: np.ndarray) -> np.ndarray:
        x0, y0, x1, y1 = tight(f, ground)
        return f[y0:y1, x0:x1]

    old_crops = [crop_her(f) for f in old_frames]
    new_crops = [crop_her(f) for f in new_frames]
    new_sigs = [sig(c) for c in new_crops]
    picks = np.linspace(len(old_crops) * 0.1, len(old_crops) * 0.9, 4).astype(int)
    pairs, scores = [], []
    for p in picks:
        s = sig(old_crops[p])
        best = int(np.argmin([np.abs(s - n).mean() for n in new_sigs]))
        a, b = old_crops[p], new_crops[best]
        ma = np.abs(a.astype(np.int16) - ground).sum(axis=2) > 30
        mb = np.abs(b.astype(np.int16) - ground).sum(axis=2) > 30
        scores.append((tenengrad(a, ma), tenengrad(b, mb), float(np.abs(s - new_sigs[best]).mean())))
        pairs.append((a, b))
    # The sheet: each pair whole, then the face of the first pair 3x, nearest neighbour.
    tile_h = max(max(a.shape[0], b.shape[0]) for a, b in pairs)
    tile_w = max(max(a.shape[1], b.shape[1]) for a, b in pairs)
    face = lambda c: Image.fromarray(c[: c.shape[0] * 2 // 5, c.shape[1] // 6 : c.shape[1] * 5 // 6]).resize(
        (c.shape[1] * 2 // 3 * 3, c.shape[0] * 2 // 5 * 3), Image.NEAREST)
    fa, fb = face(pairs[0][0]), face(pairs[0][1])
    W = max(len(pairs) * (tile_w + 10), fa.width + fb.width + 30) + 20
    H = 2 * (tile_h + 30) + max(fa.height, fb.height) + 60
    sheet = Image.new("RGB", (W, H), (40, 40, 48))
    d = ImageDraw.Draw(sheet)
    for r, label in enumerate(("0.9.0 (cu), anh Ghostty ve", "moi, anh Ghostty ve")):
        y = 10 + r * (tile_h + 30)
        d.text((10, y), label, fill=(255, 230, 120))
        for i, pair in enumerate(pairs):
            sheet.paste(Image.fromarray(pair[r]), (10 + i * (tile_w + 10), y + 16))
            d.text((10 + i * (tile_w + 10), y + 16 + pair[r].shape[0] + 1), f"Tenengrad {scores[i][r]:.0f}", fill=(200, 200, 200))
    y = 2 * (tile_h + 30) + 20
    d.text((10, y), "mat, phong to 3 lan (khong lam muot): cu | moi", fill=(255, 230, 120))
    sheet.paste(fa, (10, y + 16))
    sheet.paste(fb, (fa.width + 30, y + 16))
    sheet.save(out / "sharp.png")
    return {"pairs": [{"old_tenengrad": round(a, 1), "new_tenengrad": round(b, 1), "pose_gap": round(g, 2)} for a, b, g in scores],
            "old_px": [int(pairs[0][0].shape[1]), int(pairs[0][0].shape[0])], "new_px": [int(pairs[0][1].shape[1]), int(pairs[0][1].shape[0])]}


def same_drawing(old: list, new: list, starts: tuple[float, float], out: Path) -> dict:
    """One drawing as each version sent it (old drawing d, new drawing 5d), both sized as Ghostty shows them."""
    d = 300  # a front-facing pose
    ta = record_time(starts[0], (d + 0.5) / 12, 3, old[-1][0] - 1)
    tb = record_time(starts[1], (5 * d + 0.5) / 60, 3, new[-1][0] - 1)
    a, b = her(at_times(old, [ta])[0]), her(at_times(new, [tb])[0])
    sa, sb = shown(on_ground(a)), shown(on_ground(b))
    ground = np.array([250, 250, 250], np.int16)
    score = lambda im: tenengrad(np.asarray(im), np.abs(np.asarray(im, np.int16) - ground).sum(axis=2) > 30)
    face = lambda im: im.crop((im.width // 6, 0, im.width * 5 // 6, im.height * 2 // 5)).resize(
        (im.width * 2 // 3 * 3, im.height * 2 // 5 * 3), Image.NEAREST)
    fa, fb = face(sa), face(sb)
    W = 20 + a.width + 20 + b.width + 40 + sa.width + 20 + sb.width + 20
    H = 30 + max(b.height, DISPLAY_H) + 40 + fa.height + 20
    sheet = Image.new("RGB", (max(W, fa.width + fb.width + 50), H), (40, 40, 48))
    dr = ImageDraw.Draw(sheet)
    x = 20
    for label, im in ((f"cu gui: {a.width}x{a.height}", on_ground(a)), (f"moi gui: {b.width}x{b.height}", on_ground(b)),
                      (f"cu, hien {DISPLAY_H}px: Tenengrad {score(sa):.0f}", sa), (f"moi, hien {DISPLAY_H}px: Tenengrad {score(sb):.0f}", sb)):
        dr.text((x, 8), label, fill=(255, 230, 120))
        sheet.paste(im, (x, 24))
        x += im.width + (40 if im is on_ground else 20)
    y = 30 + max(b.height, DISPLAY_H) + 20
    dr.text((20, y - 14), "mat khi hien 300px, phong to 3 lan (khong lam muot): cu | moi", fill=(255, 230, 120))
    sheet.paste(fa, (20, y))
    sheet.paste(fb, (fa.width + 40, y))
    sheet.save(out / "same-drawing.png")
    return {"drawing": d, "old_sent": list(a.size), "new_sent": list(b.size),
            "old_tenengrad_at_300px": round(score(sa), 1), "new_tenengrad_at_300px": round(score(sb), 1)}


def main() -> None:
    old_run, new_run, old_film, new_film, out = map(Path, sys.argv[1:6])
    out.mkdir(parents=True, exist_ok=True)
    old, new = pictures(old_run), pictures(new_run)
    starts = tuple(json.load(open(run / "smoke.bin.meta.json"))["wall_start"] for run in (old_run, new_run))
    # Fast stretches where every in-between was kept (drawings k, k+1, k+2): the first that both records hold.
    phase = next(k / 12 for k in map(int, sys.argv[6].split(","))
                 if record_time(starts[0], k / 12, 3, old[-1][0] - 6) is not None
                 and record_time(starts[1], k / 12, 3, new[-1][0] - 6) is not None)
    result = {"sent": {"old_pictures": len(old), "new_pictures": len(new),
                       "old_size": list(old[-1][1].size), "new_size": list(new[-1][1].size)}}
    result["phase_s"] = round(phase, 3)
    result["smooth_12_frames"] = smooth(old, new, starts, phase, out)
    video(old, new, starts, phase, out)
    result["same_drawing"] = same_drawing(old, new, starts, out)
    result["sharp"] = sharp(old_film, new_film, out)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
