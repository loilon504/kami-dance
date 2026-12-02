"""Scan a ptyrun record for kitty graphics escapes (ESC _ G ... ESC \\) and anything that would break them.

Reports: how many graphics escapes, their sizes (whole escape and payload), how many were cut by another escape
before their ST, how many reads ended inside one (a reader must keep its state across reads), and base64-looking
runs printed as text (outside any escape) - what a terminal shows when it loses a graphics escape's start.
usage: python3 -I apc_scan.py <record.bin>
"""
import json
import re
import struct
import sys

B64 = re.compile(rb"[A-Za-z0-9+/]{48,}={0,2}")


def reads(path):
    data = open(path, "rb").read()
    i = 0
    while i < len(data):
        t, n = struct.unpack_from("<dI", data, i)
        yield t, data[i + 12 : i + 12 + n]
        i += 12 + n


def main():
    chunks = list(reads(sys.argv[1]))
    stream = b"".join(c for _, c in chunks)
    ends, pos = set(), 0
    for _, c in chunks:
        pos += len(c)
        ends.add(pos)
    apc, cut, split, sizes, payloads, text = 0, 0, 0, [], [], bytearray()
    keys = {}
    i, n = 0, len(stream)
    while i < n:
        b = stream[i]
        if b != 0x1B:
            text.append(b)
            i += 1
            continue
        nxt = stream[i + 1 : i + 2]
        if nxt == b"_":
            j = i + 2
            while j < n and stream[j] != 0x1B:
                j += 1
            body = stream[i + 2 : j]
            if stream[j + 1 : j + 2] != b"\\":
                cut += 1
            apc += 1
            sizes.append(j + 2 - i)
            head, _, pay = body.partition(b";")
            payloads.append(len(pay))
            for kv in head[1:].split(b","):
                k = kv.split(b"=")[0]
                keys[k.decode()] = keys.get(k.decode(), 0) + 1
            if any(i < e < j + 2 for e in range(i + 1, j + 2) if e in ends):
                split += 1
            i = j + 2
            text.append(0x20)
        elif nxt in (b"[",):
            j = i + 2
            while j < n and not (0x40 <= stream[j] <= 0x7E):
                j += 1
            i = j + 1
            text.append(0x20)
        elif nxt in (b"]", b"P"):
            j = i + 2
            while j < n and stream[j] not in (0x07, 0x1B):
                j += 1
            i = j + (2 if j < n and stream[j] == 0x1B else 1)
            text.append(0x20)
        else:
            i += 2
    leaks = B64.findall(bytes(text))
    sizes.sort(); payloads.sort()
    q = lambda xs, p: xs[min(len(xs) - 1, int(p * len(xs)))] if xs else 0
    print(json.dumps({
        "bytes": n, "reads": len(chunks), "graphics_escapes": apc, "cut_before_ST": cut,
        "split_across_reads": split, "escape_bytes_p50_p99_max": [q(sizes, .5), q(sizes, .99), sizes[-1] if sizes else 0],
        "payload_p50_max": [q(payloads, .5), payloads[-1] if payloads else 0], "keys": keys,
        "base64_runs_as_text": len(leaks), "leak_sample": leaks[0][:60].decode() if leaks else None}))


if __name__ == "__main__":
    main()
