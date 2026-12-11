"""Decode the PNGs compare.ts wrote with three decoders that share no code with it or with each other: Pillow,
libpng (through GdkPixbuf, as kitty uses libpng) and ffmpeg's own; each must give the pixels of the scanlines
compare.ts inflated (<name>.raw, None and Sub filters undone here).

usage: python3 .claude/jitless-png/decode.py <compare.ts out dir>   (no -I: numpy, Pillow, gi from the user site)
"""
import json
import subprocess
import sys
from pathlib import Path

import gi
import numpy as np
from PIL import Image

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf  # noqa: E402


def pixels(raw: bytes, width: int, height: int) -> np.ndarray:
    rows = np.frombuffer(raw, np.uint8).reshape(height, 1 + 4 * width)
    out = rows[:, 1:].reshape(height, width, 4).astype(np.uint16)
    sub = rows[:, 0] == 1
    assert set(np.unique(rows[:, 0])) <= {0, 1}
    out[sub] = np.cumsum(out[sub], axis=1) % 256
    return out.astype(np.uint8)


def pillow(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGBA"))


def libpng(path: Path) -> np.ndarray:
    pb = GdkPixbuf.Pixbuf.new_from_file(str(path))
    assert pb.get_has_alpha() and pb.get_n_channels() == 4
    w, h, stride = pb.get_width(), pb.get_height(), pb.get_rowstride()
    data = np.frombuffer(pb.get_pixels(), np.uint8)
    return np.stack([data[y * stride : y * stride + 4 * w] for y in range(h)]).reshape(h, w, 4)


def ffmpeg(path: Path, w: int, h: int) -> np.ndarray:
    data = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
                          check=True, capture_output=True).stdout
    return np.frombuffer(data, np.uint8).reshape(h, w, 4)


def main() -> None:
    folder = Path(sys.argv[1])
    names = sorted(folder.glob("*.png"))
    for png in names:
        meta = json.loads(png.with_suffix(".json").read_text())
        w, h = meta["width"], meta["height"]
        want = pixels(png.with_suffix(".raw").read_bytes(), w, h)
        for decoder, got in [("pillow", pillow(png)), ("libpng", libpng(png)), ("ffmpeg", ffmpeg(png, w, h))]:
            assert got.shape == want.shape, (png.name, decoder, got.shape)
            assert np.array_equal(got, want), (png.name, decoder)
        print(f"{png.name}: {w} x {h}, {meta['idats']} IDAT chunks, {int((want[..., 3] > 0).sum())} pixels drawn: same in all")
    print(f"{len(names)} pictures, 3 decoders: same pixels")


if __name__ == "__main__":
    main()
