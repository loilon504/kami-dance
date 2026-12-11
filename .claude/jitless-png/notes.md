# A frame with no JIT: rows in chunks of their own, runs kept

## Why

Claude Code 2.1.339 changed a mod's own code to run without a JIT ("Mods: Changed a mod's own code to run without
a JIT, so heavy computation takes longer"). `png()` ran crc32 over the whole IDAT, every byte of the frame, 60 times
a second, and wrote the clear bytes between every two rows bit by bit. With no JIT a frame took 2.8 ms (p50) at
height 7 and 7-12 ms at heights 12-15 (p99 16.4 ms, the 60 fps budget is 16.7), against 0.7 ms on 2.1.337
(`.claude/readme/notes.md` in ded73e6). Runs on 2.1.345 before this change: `smoke-before/`.

## What changed

- A: each row's deflated bytes go in an IDAT chunk of their own, whose CRC (of "IDAT" and the bytes) is stored in
  the rows file: `KDR2`, a `crc u32` after `length` in each row's header. `tools/rows.py` writes it;
  `upgrade.py` rewrote the shipped `KDR1` assets in place (deflated bytes, filters and sums unchanged:
  `verify_assets.py main`). The zlib header is a chunk of its own.
- B: the bytes between two rows (clear bytes, the filter byte, clear bytes) depend only on those two counts and
  the filter: each is made once and kept with its chunk's CRC (up to 1024, then cleared). The last block too, its
  CRC register kept so only the adler32's 4 bytes are added.
- adler32 was already combined from each row's sums.

PNGs are 8-12% bigger (a chunk header for every row and every run between rows).

## Checks

- `python3 -I .claude/jitless-png/verify_assets.py main`: 444 files, 1,204,887 rows: same bytes, crcs right.
- `node .claude/jitless-png/compare.ts <out>`: main's `png()` on main's assets against this branch's, 6300 frames
  (scale 1 and 2, 3 packs, 3 stand heights, 5 x, strips, clear rows above, below and only): every chunk CRC and
  adler32 right, the same bytes once inflated. 296.4 MB against 267.3 MB (1.109).
- `python3 .claude/jitless-png/decode.py <out>`: 36 of those PNGs (130 to 856 IDAT chunks) decoded by Pillow,
  libpng (GdkPixbuf) and ffmpeg: the same pixels as the inflated scanlines.
- `tests/canvas.test.ts`: strips, clear rows, her stand, every x, a frame the same whatever came before.
- `claude plugin test .`: all pass. `tsc -p .` (5.9.3): clean.

## Bench, no JIT (`node .claude/jitless-png/jitless.ts <out> <scale>`)

A frame made and base64'd, a new drawing each frame and her stand under her, canvas her width + 120 px a scale,
600 frames, Node 24.22.3 `--jitless`:

| scale | main p50 / p99 | branch p50 / p99 | base64 |
|---|---|---|---|
| 1 (h 7) | 1.92 / 2.20 ms | 0.25 / 0.35 ms | 57.6 -> 64.5 KB |
| 2 (h 12) | 5.21 / 6.10 ms | 0.54 / 0.66 ms | 165.9 -> 178.9 KB |

Walking (x a pixel a frame) and dancing in place give the same times. With the JIT: 0.31 -> 0.10 ms at scale 2.

## Smoke, Claude Code 2.1.345 (`bash .claude/jitless-png/smoke_ab.sh <main worktree> <out> <claude>`)

30 s each, `--fresh-home`, kitty, main and this branch taking turns on the same machine (2026-12-11). "make" is the
mod's own pace line (a frame made and base64'd, the blits posted); fps, gap p99, cores and bytes/s are smoke.py's,
while she walks. Every run passes. Files: `smoke-after/` (`ab.txt` is the script's output).

| height | make p50 / p99, main | make p50 / p99, branch | cores | gap p99 | fps | bytes/s |
|---|---|---|---|---|---|---|
| 7 (1x) | 2.8 / 5.1-5.5 ms | 0.8 / 1.1-1.4 ms | 0.371 -> 0.206 | 16.3 -> 16.3 ms | 64.0 -> 64.0 | +13% |
| 12 (2x) | 7.5 / 11.2-11.3 ms | 1.0-1.1 / 2.1-2.2 ms | 0.734 -> 0.306 | 18.5 -> 16.5 ms | 63.6 -> 64.2 | +10% |
| 15 (2x) | 6.7-6.8 / 10.1-10.5 ms | 0.8-0.9 / 2.1-2.2 ms | 0.693 -> 0.279 | 18.5 -> 17.1 ms | 63.6 -> 64.0 | +10% |

The mod's own gap p99 (its pace line): 14.9 -> 11.2-11.4 ms at 7, 20.0-20.2 -> 12.9-13.5 at 12, 19.5-19.9 ->
12.6-12.9 at 15. On 2.1.337, with a JIT, a frame was made in 0.7 ms (p50) at height 12; with none it is now 1.0-1.1.
