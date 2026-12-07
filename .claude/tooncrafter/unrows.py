"""The shipped frames back from the picture rows: tools/rows.py run backwards, checked against each row's sums.

Gives exactly the frames the mod shows (clear pixels zero), without rebuilding them with the Vulkan tools.

usage: python -I unrows.py <rows dir: p0000.bin ...> <out dir>   writes f0000.png ... (the PAD columns cut off)
"""
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

PAD = 1
ADLER = 65521


def picture(data: bytes) -> np.ndarray:
    assert data[:4] == b"KDR1"
    w, h = struct.unpack_from("<HH", data, 4)
    heads = [struct.unpack_from("<BHHI", data, 8 + 9 * y) for y in range(h)]
    at = 8 + 9 * h
    out = np.empty((h, w, 4), np.uint8)
    for y, (kind, s1, s2, length) in enumerate(heads):
        raw = zlib.decompressobj(-15).decompress(data[at : at + length])
        at += length
        d = np.frombuffer(raw, np.uint8)
        assert len(d) == 4 * w, (y, len(d))
        n = len(d)
        assert int(d.astype(np.int64).sum() % ADLER) == s1
        assert int(((n - np.arange(n)) * d.astype(np.int64)).sum() % ADLER) == s2
        px = d.reshape(w, 4)
        if kind == 1:
            px = (np.cumsum(px.astype(np.int64), axis=0) % 256).astype(np.uint8)
        out[y] = px
    return out[:, PAD : w - PAD]


def main() -> None:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for pack in sorted(src.glob("p*.bin")):
        data = pack.read_bytes()
        assert data[:4] == b"KDP1"
        count = struct.unpack_from("<H", data, 4)[0]
        lengths = struct.unpack_from(f"<{count}I", data, 6)
        at = 6 + 4 * count
        for length in lengths:
            Image.fromarray(picture(data[at : at + length]), "RGBA").save(out / f"f{n:04d}.png")
            at += length
            n += 1
    print(f"{n} frames in {out}")


if __name__ == "__main__":
    main()
