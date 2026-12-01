"""Halve clear-ground RGBA frames (scale 2 to scale 1), premultiplied so her edges do not darken.

usage: python -I shrink.py <in dir> <out dir>
"""
import sys
from pathlib import Path

from PIL import Image


def main() -> None:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for path in sorted(src.glob("f*.png")):
        big = Image.open(path).convert("RGBA")
        small = big.convert("RGBa").resize((big.width // 2, big.height // 2), Image.LANCZOS).convert("RGBA")
        small.save(out / path.name)


if __name__ == "__main__":
    main()
