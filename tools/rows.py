"""Build the picture rows the mod builds her frames from: each row of each frame deflated on its own.

At 60 frames a second the mod sends the terminal a PNG of her whole walk with her at any pixel, and it has no
compressor: it splices these rows, each deflated ahead and byte aligned (a full flush after each, so no row
refers to another), between runs of clear pixels it writes itself. A row is filtered None or Sub only, which
look at nothing above it, so any row can start a picture (a strip over a diff's coloured rows) and she can stand
at any x: a clear column is added either side of her, so the pixels around her filter to zero. Each row goes in
a PNG chunk of its own, and its checksums are stored here: the mod's code runs with no JIT, too slow to read every
byte of a frame 60 times a second.

One picture's rows (a stand file holds one):
  "KDR2", width u16, height u16, then per row: filter u8, s1 u16, s2 u16, length u32, crc u32
  (s1, s2: the row's filtered bytes for adler32, sum and weighted sum mod 65521; length of its deflated bytes;
  crc: crc32 of "IDAT" and its deflated bytes, the CRC of the row's own IDAT chunk),
  then every row's deflated bytes, in order. Little-endian.
A pack holds a sixth of a second of the dance, PACK pictures in order, so the mod reads six small files a second, each
under the 4 MiB a mod may read at once:
  "KDP1", count u16, then count lengths u32, then each picture's rows as above, in order.

usage: python -I rows.py <png dir> <out dir> [--measure]
  writes <out dir>/p0000.bin ... from <png dir>/f0000.png ... (PACK a file), and <out dir>/stand-<height>.bin for
  heights 3 to 15, sized to the frames: 168 x 192 is scale 1, 336 x 384 scale 2
  --measure: print the total size for each filter choice and write nothing
"""
import struct
import sys
import zlib
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE_W, BASE_H = 168, 192  # the frames at scale 1
FEET_X = 84  # where her feet stand in the frames at scale 1 (median of feet spans)
PAD = 1  # clear columns added either side
SS = 8  # supersampling for the stand
ASPECT = 0.875  # width / height of the frames: 7 cells by 4 rows of 1:2 cells
ADLER = 65521
PACK = 10  # pictures a pack: a sixth of a second of the dance at 60 a second
READ_LIMIT = 4 * 1024 * 1024  # the most `$.fs.read` hands a mod


def clean(rgba: np.ndarray) -> np.ndarray:
    """Clear pixels made zero, and a clear column either side."""
    out = np.zeros((rgba.shape[0], rgba.shape[1] + 2 * PAD, 4), np.uint8)
    out[:, PAD : PAD + rgba.shape[1]] = rgba
    out[out[..., 3] == 0] = 0
    return out


def filtered(row: bytes, kind: int) -> bytes:
    if kind == 0:
        return row
    a = np.frombuffer(row, np.uint8).astype(np.int16)
    left = np.concatenate([np.zeros(4, np.int16), a[:-4]])
    return ((a - left) % 256).astype(np.uint8).tobytes()


def deflated(data: bytes) -> bytes:
    c = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
    return c.compress(data) + c.flush(zlib.Z_FULL_FLUSH)


def sums(data: bytes) -> tuple[int, int]:
    d = np.frombuffer(data, np.uint8).astype(np.int64)
    n = len(d)
    return int(d.sum() % ADLER), int(((n - np.arange(n)) * d).sum() % ADLER)


def rows_file(rgba: np.ndarray, kinds: tuple[int, ...]) -> bytes:
    h, w = rgba.shape[:2]
    head, body = [b"KDR2", struct.pack("<HH", w, h)], []
    for y in range(h):
        raw = rgba[y].tobytes()
        kind = min(kinds, key=lambda k: len(deflated(filtered(raw, k))))
        data = filtered(raw, kind)
        packed = deflated(data)
        s1, s2 = sums(data)
        head.append(struct.pack("<BHHII", kind, s1, s2, len(packed), zlib.crc32(b"IDAT" + packed)))
        body.append(packed)
    return b"".join(head + body)


def pack_file(pictures: list[bytes]) -> bytes:
    return b"".join([b"KDP1", struct.pack("<H", len(pictures))] + [struct.pack("<I", len(p)) for p in pictures] + pictures)


def stand(rows: int, scale: int) -> np.ndarray:
    """The disc she floats on, one text row tall at this height: a thin pale top, a pink rim, a soft glow."""
    frame_w, frame_h = BASE_W * scale, BASE_H * scale
    row_px = round(frame_h / rows)
    w, h = frame_w * SS, row_px * SS
    cx = FEET_X * scale * SS
    rx, ry = min(47.0 * scale, frame_w * 0.3) * SS, 2.6 * scale * SS
    top_y, thick = 3.0 * scale * SS, 2.2 * scale * SS

    glow = Image.new("L", (w, h), 0)
    ImageDraw.Draw(glow).ellipse((cx - rx * 0.95, top_y, cx + rx * 0.95, top_y + 9 * scale * SS), fill=150)
    glow = glow.filter(ImageFilter.GaussianBlur(4 * scale * SS))
    side = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(side)
    d.ellipse((cx - rx, top_y - ry + thick, cx + rx, top_y + ry + thick), fill=255)
    d.rectangle((cx - rx, top_y, cx + rx, top_y + thick), fill=255)
    face = Image.new("L", (w, h), 0)
    ImageDraw.Draw(face).ellipse((cx - rx, top_y - ry, cx + rx, top_y + ry), fill=255)
    edge = Image.new("L", (w, h), 0)
    ImageDraw.Draw(edge).ellipse((cx - rx, top_y - ry, cx + rx, top_y + ry), outline=255, width=int(0.7 * scale * SS))

    def layer(mask: Image.Image, rgb: tuple[int, int, int]) -> np.ndarray:
        a = np.asarray(mask, np.float32) / 255
        return np.dstack([np.broadcast_to(np.float32(c), a.shape) for c in rgb] + [a])

    def over(top: np.ndarray, under: np.ndarray) -> np.ndarray:
        a = top[..., 3:] + under[..., 3:] * (1 - top[..., 3:])
        rgb = (top[..., :3] * top[..., 3:] + under[..., :3] * under[..., 3:] * (1 - top[..., 3:])) / np.maximum(a, 1e-6)
        return np.concatenate([rgb, a], -1)

    y = np.arange(h, dtype=np.float32)[:, None]
    t = np.clip((y - (top_y - ry)) / (2 * ry), 0, 1)
    face_rgb = np.empty((h, w, 3), np.float32)
    face_rgb[..., 0] = 255
    face_rgb[..., 1] = 246 - 22 * t
    face_rgb[..., 2] = 250 - 14 * t
    face_layer = np.concatenate([face_rgb, (np.asarray(face, np.float32) / 255)[..., None]], -1)
    img = layer(glow, (255, 140, 200))
    img = over(layer(side, (214, 120, 168)), img)
    img = over(face_layer, img)
    img = over(layer(edge, (246, 214, 160)), img)
    rgba = np.concatenate([img[..., :3], img[..., 3:] * 255], -1).clip(0, 255).astype(np.uint8)
    # Downsampled premultiplied so the edges do not darken.
    small = Image.fromarray(rgba, "RGBA").convert("RGBa").resize((frame_w, row_px), Image.LANCZOS).convert("RGBA")
    return np.asarray(small)


def picture_rows(args: tuple[Path, tuple[int, ...]]) -> bytes:
    path, kinds = args
    return rows_file(clean(np.asarray(Image.open(path).convert("RGBA"))), kinds)


def main() -> None:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    frames = sorted(src.glob("f*.png"))
    width, height = Image.open(frames[0]).size
    scale = height // BASE_H
    if (width, height) != (BASE_W * scale, BASE_H * scale):
        sys.exit(f"frames are {width} x {height}, not {BASE_W} x {BASE_H} times a whole scale")
    with Pool() as pool:
        if "--measure" in sys.argv:
            pngs = sum(p.stat().st_size for p in frames)
            print(f"{len(frames)} frames at scale {scale}, PNG files {pngs / 1e6:.2f} MB")
            for name, kinds in [("none", (0,)), ("sub", (1,)), ("none|sub", (0, 1))]:
                total = sum(map(len, pool.map(picture_rows, [(p, kinds) for p in frames], chunksize=8)))
                print(f"  rows {name:9s} {total / 1e6:.2f} MB")
            return
        pictures = pool.map(picture_rows, [(p, (0, 1)) for p in frames], chunksize=8)
    out.mkdir(parents=True, exist_ok=True)
    total = 0
    for n in range(0, len(pictures), PACK):
        data = pack_file(pictures[n : n + PACK])
        if len(data) > READ_LIMIT:
            sys.exit(f"pack {n // PACK} is {len(data)} bytes, over the {READ_LIMIT} a mod may read")
        (out / f"p{n // PACK:04d}.bin").write_bytes(data)
        total += len(data)
    for rows in range(3, 16):
        data = rows_file(clean(stand(rows, scale)), (0, 1))
        (out / f"stand-{rows}.bin").write_bytes(data)
        total += len(data)
    packs = (len(pictures) + PACK - 1) // PACK
    print(f"{len(pictures)} frames at scale {scale} in {packs} packs and 13 stands: {total / 1e6:.2f} MB in {out}")


if __name__ == "__main__":
    main()
