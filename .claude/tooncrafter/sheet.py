"""Contact sheet of RGBA frames on a dark ground, each labelled.

usage: python -I sheet.py <out.png> <cols> <scale> <label=path> ...
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def main() -> None:
    out, cols, scale, *items = sys.argv[1:]
    cols, scale = int(cols), float(scale)
    pics = []
    for item in items:
        label, path = item.split("=", 1)
        im = Image.open(path).convert("RGBA")
        im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
        pics.append((label, im))
    w = max(p.width for _, p in pics)
    h = max(p.height for _, p in pics) + 14
    rows = (len(pics) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * w, rows * h), (32, 34, 40, 255))
    draw = ImageDraw.Draw(sheet)
    for i, (label, im) in enumerate(pics):
        x, y = (i % cols) * w, (i // cols) * h
        sheet.alpha_composite(im, (x, y + 14))
        draw.text((x + 3, y + 1), label, fill=(230, 230, 230, 255))
    sheet.convert("RGB").save(out)


if __name__ == "__main__":
    main()
