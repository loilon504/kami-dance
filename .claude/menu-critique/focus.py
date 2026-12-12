"""Print a capture's pane with reversed (focused) cells marked as [[...]], from tmux capture-pane -e output.

usage: python3 -I focus.py <capture.ansi> [first column]
"""
import re
import sys

ESC = re.compile(r"\x1b\[([0-9;]*)m")


def marked(line: str) -> str:
    out, reverse, at = [], False, 0
    for m in ESC.finditer(line):
        text = line[at:m.start()]
        out.append(text)
        at = m.end()
        codes = [c for c in m.group(1).split(";") if c] or ["0"]
        i = 0
        was = reverse
        while i < len(codes):
            c = codes[i]
            if c in ("38", "48"):
                i += 3 if codes[i + 1:i + 2] == ["5"] else 5
                continue
            if c == "0":
                reverse = False
            elif c == "7":
                reverse = True
            elif c == "27":
                reverse = False
            i += 1
        if reverse != was:
            out.append("[[" if reverse else "]]")
    out.append(line[at:])
    if reverse:
        out.append("]]")
    return "".join(out)


def main() -> None:
    for line in open(sys.argv[1], encoding="utf-8", errors="replace").read().splitlines():
        text = ESC.sub("", marked(line).replace("\x1b", "\x1b"))
        bar = text.find("│", 60)
        if bar >= 0:
            print(text[bar:])


if __name__ == "__main__":
    main()
