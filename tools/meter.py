"""How smoothly pictures reach the terminal in a ptyrun record: kitty graphics images, their rate and the gaps between.

usage: python3 -I meter.py <record.bin> [--from S] [--to S] [--walks LOG] [--group MS]
An image is a kitty graphics command that carries an action (a=T, a=t, a=p): its first chunk; the chunks after it
carry only m=. Images no more than --group ms apart (default 4) are one frame: the strips of one frame come together.
--walks: measure only inside the walks the mod logged (KAMI_DANCE_LOG lines "walk A -> B at T for M ms", T on the
wall clock), placed on the record by its .meta.json wall_start.
Prints one JSON object: frames, frames/s, gaps between frames (p50, p99, max ms), bytes/s, the CPU sample if any.
"""
import json
import os
import re
import struct
import sys


def frames_of(path: str, group: float = 0.004) -> tuple[list[float], list[tuple[float, int]]]:
    """The start time of each frame, and (time, length) of each read."""
    data = open(path, "rb").read()
    at, starts, reads, carry = 0, [], [], b""
    while at + 12 <= len(data):
        t, n = struct.unpack_from("<dI", data, at)
        chunk = data[at + 12 : at + 12 + n]
        at += 12 + n
        reads.append((t, n))
        # A command split across reads is counted at the read that ends its header.
        buf = carry + chunk
        found = list(re.finditer(rb"\x1b_G([^;\x1b]*)[;\x1b]", buf))
        for m in found:
            keys = m.group(1).split(b",")
            if any(k.startswith(b"a=") and k != b"a=d" for k in keys):
                starts.append(t)
        carry = buf[found[-1].end() :][-64:] if found else buf[-64:]
    frames: list[float] = []
    for t in starts:
        if not frames or t - frames[-1] > group:
            frames.append(t)
    return frames, reads


def bytes_of(path: str) -> bytes:
    """Every byte the command wrote, the record's timestamps taken out."""
    data, at, out = open(path, "rb").read(), 0, []
    while at + 12 <= len(data):
        n = struct.unpack_from("<dI", data, at)[1]
        out.append(data[at + 12 : at + 12 + n])
        at += 12 + n
    return b"".join(out)


def walks_of(log: str, wall_start: float) -> list[tuple[float, float]]:
    """The mod's logged walks as (from, to) seconds into the record."""
    out = []
    for line in open(log, encoding="utf8"):
        m = re.search(r"^walk \S+ -> \S+ at (\d+) for (\d+) ms", line)
        if m:
            t0 = int(m.group(1)) / 1000 - wall_start
            out.append((t0, t0 + int(m.group(2)) / 1000))
    return out


def stats(frames: list[float], windows: list[tuple[float, float]]) -> dict:
    """Frames and the gaps between consecutive ones, inside the windows."""
    inside, gaps, span = 0, [], 0.0
    for a, b in windows:
        f = [t for t in frames if a <= t <= b]
        inside += len(f)
        gaps += [y - x for x, y in zip(f, f[1:])]
        if len(f) > 1:
            span += f[-1] - f[0]
    out: dict = {"frames": inside, "windows": len(windows), "seconds": round(span, 2)}
    if len(gaps) > 1:
        gaps.sort()
        pick = lambda q: gaps[min(len(gaps) - 1, int(q * len(gaps)))]
        out.update(
            fps=round(sum(1 for _ in gaps) / span, 2) if span else 0,
            gap_ms={"p50": round(pick(0.5) * 1000, 1), "p99": round(pick(0.99) * 1000, 1), "max": round(gaps[-1] * 1000, 1)},
        )
    return out


def measure(path: str, t_from: float = 0.0, t_to: float = 1e9, walks: str | None = None, group: float = 0.004) -> dict:
    frames, reads = frames_of(path, group)
    meta_path = path + ".meta.json"
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    out: dict = {"all": stats(frames, [(t_from, t_to)])}
    nbytes = sum(n for t, n in reads if t_from <= t <= t_to)
    last = min(t_to, reads[-1][0]) if reads else t_from
    out["bytes_per_s"] = round(nbytes / max(1e-9, last - t_from))
    if walks:
        windows = [(max(a, t_from), min(b, t_to)) for a, b in walks_of(walks, meta.get("wall_start", 0)) if b > t_from and a < t_to]
        out["walking"] = stats(frames, windows)
    if "cpu" in meta:
        out["cpu_cores"] = round(meta["cpu"]["cores"], 3)
    return out


def main() -> None:
    args = sys.argv[1:]
    opt = lambda name, default: args[args.index(name) + 1] if name in args else default
    print(json.dumps(measure(args[0], float(opt("--from", 0)), float(opt("--to", 1e9)), opt("--walks", None),
                             float(opt("--group", 4)) / 1000)))


if __name__ == "__main__":
    main()
