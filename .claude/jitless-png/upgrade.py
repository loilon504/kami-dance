"""Rewrite assets/rows from KDR1 to KDR2 in place: each row's header gains crc u32, crc32 of "IDAT" and its
deflated bytes (tools/rows.py now writes KDR2 itself). Every row's deflated bytes, filter and sums are kept as they
are; the packs (KDP1) keep their layout, each picture in it rewritten.

usage: python3 -I .claude/jitless-png/upgrade.py assets/rows
"""
import struct
import sys
import zlib
from pathlib import Path

READ_LIMIT = 4 * 1024 * 1024


def upgrade_rows(data: bytes) -> bytes:
    if data[:4] != b"KDR1":
        raise ValueError(f"not KDR1: {data[:4]!r}")
    w, h = struct.unpack_from("<HH", data, 4)
    heads = [struct.unpack_from("<BHHI", data, 8 + 9 * y) for y in range(h)]
    body = data[8 + 9 * h :]
    if sum(head[3] for head in heads) != len(body):
        raise ValueError("rows' lengths do not add up to the body")
    out, at = [b"KDR2", struct.pack("<HH", w, h)], 0
    for kind, s1, s2, length in heads:
        out.append(struct.pack("<BHHII", kind, s1, s2, length, zlib.crc32(b"IDAT" + body[at : at + length])))
        at += length
    return b"".join(out) + body


def upgrade_pack(data: bytes) -> bytes:
    if data[:4] != b"KDP1":
        raise ValueError(f"not KDP1: {data[:4]!r}")
    (count,) = struct.unpack_from("<H", data, 4)
    lengths = struct.unpack_from(f"<{count}I", data, 6)
    at, pictures = 6 + 4 * count, []
    for length in lengths:
        pictures.append(upgrade_rows(data[at : at + length]))
        at += length
    if at != len(data):
        raise ValueError("pack has bytes past its pictures")
    return b"".join([b"KDP1", struct.pack("<H", count)] + [struct.pack("<I", len(p)) for p in pictures] + pictures)


def main() -> None:
    root = Path(sys.argv[1])
    files = sorted(root.glob("*x/*.bin"))
    grown = 0
    for path in files:
        data = path.read_bytes()
        new = upgrade_pack(data) if path.name.startswith("p") else upgrade_rows(data)
        if len(new) > READ_LIMIT:
            sys.exit(f"{path} would be {len(new)} bytes, over the {READ_LIMIT} a mod may read")
        path.write_bytes(new)
        grown += len(new) - len(data)
    print(f"{len(files)} files upgraded, {grown} bytes added")


if __name__ == "__main__":
    main()
