"""Check assets/rows (KDR2) against the KDR1 files at a git commit: same files, same filter, sums, lengths and
deflated bytes for every row, and each row's crc equal to crc32 of "IDAT" and its deflated bytes.

usage: python3 -I .claude/jitless-png/verify_assets.py <commit> (from the repo's root)
"""
import struct
import subprocess
import sys
import zlib
from pathlib import Path


def rows(data: bytes, version: int) -> tuple[int, int, list[tuple], list[bytes]]:
    assert data[:4] == f"KDR{version}".encode(), data[:4]
    size = 9 if version == 1 else 13
    w, h = struct.unpack_from("<HH", data, 4)
    heads = [struct.unpack_from("<BHHI" if version == 1 else "<BHHII", data, 8 + size * y) for y in range(h)]
    at, body = 8 + size * h, []
    for head in heads:
        body.append(data[at : at + head[3]])
        at += head[3]
    assert at == len(data), "bytes past the rows"
    return w, h, heads, body


def pictures(data: bytes) -> list[bytes]:
    if data[:4] != b"KDP1":
        return [data]
    (count,) = struct.unpack_from("<H", data, 4)
    lengths = struct.unpack_from(f"<{count}I", data, 6)
    at, out = 6 + 4 * count, []
    for length in lengths:
        out.append(data[at : at + length])
        at += length
    assert at == len(data), "bytes past the pictures"
    return out


def main() -> None:
    commit = sys.argv[1]
    names = subprocess.run(["git", "ls-tree", "-r", "--name-only", commit, "assets/rows"], check=True,
                           capture_output=True, text=True).stdout.split()
    now = sorted(str(p) for p in Path("assets/rows").glob("*x/*.bin"))
    assert sorted(names) == now, "not the same files"
    checked = 0
    for name in names:
        old = subprocess.run(["git", "show", f"{commit}:{name}"], check=True, capture_output=True).stdout
        new = Path(name).read_bytes()
        olds, news = pictures(old), pictures(new)
        assert len(olds) == len(news), name
        for o, n in zip(olds, news):
            ow, oh, oheads, obody = rows(o, 1)
            nw, nh, nheads, nbody = rows(n, 2)
            assert (ow, oh) == (nw, nh), name
            assert obody == nbody, f"{name}: deflated bytes changed"
            for oh_, nh_, data in zip(oheads, nheads, nbody):
                assert oh_ == nh_[:4], f"{name}: row header changed"
                assert nh_[4] == zlib.crc32(b"IDAT" + data), f"{name}: wrong crc"
                checked += 1
    print(f"{len(names)} files, {checked} rows: same bytes, crcs right")


if __name__ == "__main__":
    main()
