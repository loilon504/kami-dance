"""Frames a second while she dances in place, from a tools/smoke.py run.

usage: python3 -I .claude/bench/still.py <run dir> [--margin S] [--png OUT]
Takes the record's measured window (from a third of its length, as smoke.py does, to its end), cuts out each logged
walk widened by --margin seconds (default 0.4: the pulse turns fast 0.3 s before a walk), and counts the frames left.
--png: also writes the last picture sent while she stood, as the terminal received it.
"""
import base64
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import meter  # noqa: E402


def standing(run: Path, margin: float) -> tuple[list[tuple[float, float]], list[float]]:
    record = str(run / "smoke.bin")
    meta = json.load(open(record + ".meta.json"))
    frames, reads = meter.frames_of(record)
    end = reads[-1][0]
    start = end / 3
    walks = sorted(meter.walks_of(str(run / "kami.log"), meta["wall_start"]))
    windows, at = [], start
    for a, b in walks:
        if a - margin > at:
            windows.append((at, min(end, a - margin)))
        at = max(at, b + margin)
    if at < end:
        windows.append((at, end))
    return [(a, b) for a, b in windows if b - a >= 1.0], frames


def last_png(run: Path, t_to: float) -> bytes | None:
    """The last whole picture (all chunks) whose command started before t_to."""
    data = open(run / "smoke.bin", "rb").read()
    at, buf, marks = 0, bytearray(), []
    import struct

    while at + 12 <= len(data):
        t, n = struct.unpack_from("<dI", data, at)
        marks.append((len(buf), t))
        buf += data[at + 12 : at + 12 + n]
        at += 12 + n
    pngs, cur, cur_t = [], None, 0.0
    times = iter(marks)
    mark = next(times, None)
    for m in re.finditer(rb"\x1b_G([^;\x1b]*);([^\x1b]*)\x1b\\", bytes(buf)):
        while mark is not None and mark[0] <= m.start():
            cur_t = mark[1]
            mark = next(times, None)
        keys = m.group(1).split(b",")
        if any(k.startswith(b"a=") for k in keys):
            cur = [cur_t, []]
        if cur is None:
            continue
        cur[1].append(m.group(2))
        if b"m=0" in keys or not any(k.startswith(b"m=") for k in keys):
            pngs.append((cur[0], base64.b64decode(b"".join(cur[1]))))
            cur = None
    before = [p for t, p in pngs if t <= t_to]
    return before[-1] if before else None


def main() -> None:
    args = sys.argv[1:]
    run = Path(args[0])
    margin = float(args[args.index("--margin") + 1]) if "--margin" in args else 0.4
    windows, frames = standing(run, margin)
    count = sum(1 for t in frames for a, b in windows if a <= t <= b)
    seconds = sum(b - a for a, b in windows)
    gaps = sorted(y - x for a, b in windows for x, y in zip([t for t in frames if a <= t <= b], [t for t in frames if a <= t <= b][1:]))
    out = {
        "windows": [(round(a, 2), round(b, 2)) for a, b in windows],
        "seconds": round(seconds, 2),
        "frames": count,
        "fps": round(count / seconds, 2) if seconds else 0,
    }
    if gaps:
        out["gap_ms"] = {"p50": round(gaps[len(gaps) // 2] * 1000, 1), "p99": round(gaps[min(len(gaps) - 1, int(0.99 * len(gaps)))] * 1000, 1)}
    if "--png" in args and windows:
        png = last_png(run, windows[-1][1])
        if png:
            Path(args[args.index("--png") + 1]).write_bytes(png)
            out["png"] = args[args.index("--png") + 1]
    print(json.dumps(out))


if __name__ == "__main__":
    main()
