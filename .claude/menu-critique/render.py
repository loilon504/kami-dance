"""tmux capture-pane -e output as an HTML page of terminal cells, then a PNG through headless Chrome.

Reads SGR only (what capture-pane -e writes): bold, dim, italic, underline, reverse, 16/256/truecolour fore- and
background. Dim is drawn as the foreground at half strength over the background, as Ghostty does. The page uses Maple
Mono NF with Noto Sans Symbols 2 for the sextants, 14 px, line height 1.25.

usage: python3 -I render.py <captures dir> [--light NAME ...]
  writes <name>.html and <name>.png beside each <name>.ansi; --light renders those scenarios on a light ground.
"""
import html
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

DARK = {"fg": (220, 220, 214), "bg": (24, 24, 30)}
LIGHT = {"fg": (36, 36, 40), "bg": (250, 250, 247)}
BASE16 = [(0, 0, 0), (205, 49, 49), (13, 188, 121), (229, 229, 16), (36, 114, 200), (188, 63, 188), (17, 168, 205),
          (229, 229, 229), (102, 102, 102), (241, 76, 76), (35, 209, 139), (245, 245, 67), (59, 142, 234),
          (214, 112, 214), (41, 184, 219), (255, 255, 255)]
CELL_W, CELL_H = 8.4, 17.5


def colour256(n: int) -> tuple[int, int, int]:
    if n < 16:
        return BASE16[n]
    if n < 232:
        n -= 16
        steps = [0, 95, 135, 175, 215, 255]
        return steps[n // 36], steps[(n // 6) % 6], steps[n % 6]
    v = 8 + (n - 232) * 10
    return v, v, v


def css(c: tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % c


def mix(a, b, t):
    return tuple(round(a[i] * t + b[i] * (1 - t)) for i in range(3))


def render(text: str, ground: dict) -> str:
    state = {"fg": None, "bg": None, "bold": False, "dim": False, "italic": False, "under": False, "rev": False}
    out = []
    for line in text.rstrip("\n").split("\n"):
        parts = re.split(r"(\x1b\[[0-9;:]*m)", line)
        row = []
        for part in parts:
            if part.startswith("\x1b["):
                codes = [int(c) if c else 0 for c in part[2:-1].replace(":", ";").split(";")]
                i = 0
                while i < len(codes):
                    c = codes[i]
                    if c == 0:
                        state.update(fg=None, bg=None, bold=False, dim=False, italic=False, under=False, rev=False)
                    elif c == 1:
                        state["bold"] = True
                    elif c == 2:
                        state["dim"] = True
                    elif c == 3:
                        state["italic"] = True
                    elif c == 4:
                        state["under"] = True
                    elif c == 7:
                        state["rev"] = True
                    elif c == 22:
                        state.update(bold=False, dim=False)
                    elif c == 23:
                        state["italic"] = False
                    elif c == 24:
                        state["under"] = False
                    elif c == 27:
                        state["rev"] = False
                    elif 30 <= c <= 37 or 90 <= c <= 97:
                        state["fg"] = BASE16[c - 30 if c < 90 else c - 90 + 8]
                    elif 40 <= c <= 47 or 100 <= c <= 107:
                        state["bg"] = BASE16[c - 40 if c < 100 else c - 100 + 8]
                    elif c == 39:
                        state["fg"] = None
                    elif c == 49:
                        state["bg"] = None
                    elif c in (38, 48) and i + 1 < len(codes):
                        key = "fg" if c == 38 else "bg"
                        if codes[i + 1] == 5 and i + 2 < len(codes):
                            state[key] = colour256(codes[i + 2])
                            i += 2
                        elif codes[i + 1] == 2 and i + 4 < len(codes):
                            state[key] = tuple(codes[i + 2:i + 5])
                            i += 4
                    i += 1
                continue
            if not part:
                continue
            fg = state["fg"] or ground["fg"]
            bg = state["bg"] or ground["bg"]
            if state["rev"]:
                fg, bg = bg, fg
            if state["dim"]:
                fg = mix(fg, bg, 0.5)
            style = [f"color:{css(fg)}"]
            if bg != ground["bg"]:
                style.append(f"background:{css(bg)}")
            if state["bold"]:
                style.append("font-weight:700")
            if state["italic"]:
                style.append("font-style:italic")
            if state["under"]:
                style.append("text-decoration:underline")
            row.append(f'<span style="{";".join(style)}">{cells(part)}</span>')
        out.append("".join(row))
    return "\n".join(out)


def cells(text: str) -> str:
    """Each character in a box one cell wide (two for wide ones), so glyphs from a fallback font keep the grid."""
    out = []
    for ch in text:
        if ch == " ":
            out.append(" ")
        elif unicodedata.combining(ch):
            out.append(html.escape(ch))
        else:
            wide = unicodedata.east_asian_width(ch) in ("W", "F")
            out.append(f'<i class="{'w' if wide else 'c'}">{html.escape(ch)}</i>')
    return "".join(out)


def page(body: str, ground: dict, title: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>
html,body{{margin:0;background:{css(ground['bg'])}}}
pre{{margin:0;padding:12px;font:14px/1.25 'Maple Mono NF','Noto Sans Symbols2','DejaVu Sans Mono',monospace;
color:{css(ground['fg'])};font-variant-ligatures:none;white-space:pre}}
i{{font-style:inherit;display:inline-block;width:1ch;overflow:visible;text-align:center}} i.w{{width:2ch}}
</style></head><body><pre>{body}</pre></body></html>
"""


def main() -> None:
    folder = Path(sys.argv[1]).resolve()
    light = set(sys.argv[sys.argv.index("--light") + 1:]) if "--light" in sys.argv else set()
    for ansi in sorted(folder.glob("*.ansi")):
        name = ansi.stem
        ground = LIGHT if any(name.startswith(s) for s in light) else DARK
        text = ansi.read_text()
        lines = text.rstrip("\n").split("\n")
        cols = max((len(re.sub(r"\x1b\[[0-9;:]*m", "", l)) for l in lines), default=80)
        target = ansi.with_suffix(".html")
        target.write_text(page(render(text, ground), ground, name))
        width, height = int(cols * CELL_W + 40), int(len(lines) * CELL_H + 40)
        subprocess.run(["google-chrome", "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                        "--user-data-dir=" + str(Path(sys.argv[0]).resolve().parent / ".chrome-profile"),
                        f"--window-size={width},{height}", f"--screenshot={ansi.with_suffix('.png')}",
                        target.as_uri()], capture_output=True, timeout=60)
        print(name, flush=True)


if __name__ == "__main__":
    main()
