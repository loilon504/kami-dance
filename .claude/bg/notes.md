# Background sessions: base64 in the chat - notes

Branch `bg-sextants` (from `origin/main` 8fe3b5d, 0.11.0). Task: in a Claude session started with `claude --bg`
and watched with `claude attach` (here a herdr pane), a line of random letters sometimes shows in the chat. Find
where it comes from; if it is the mod's pictures, stop it.

## What it is
The letters are base64 from one of her kitty graphics escapes (`ESC _ G ... ; <base64> ESC \`), printed as text.
In a background session Claude Code 2.1.334 runs `claude --bg` -> bg-pty-host -> daemon -> the viewer
(`claude attach`). When a viewer attaches, the byte stream it is given can start inside a graphics escape: the
terminal never sees the `ESC _ G` that opened it, so the rest of its payload is plain text.

Where the base64 starts, in the records with a leak: 28 or 79 bytes after the viewer's own `Attaching...` line, right
after the viewer's setup escapes (`ESC ] 7501;? ESC \`, or `ESC [ ? 1003h ESC [ ?`): the stream was joined mid-escape.

Not the mod and not herdr: in the earlier session, `replay.py` (the same bytes fed to herdr 0.9.5),
`slow_smoke.py` (a slow reader) and `herdr_claude.py` (Claude with the mod in a herdr pane, not in the background)
found 0 cut escapes and 0 base64 printed as text in about 250 000 graphics escapes. Only the attach path leaks.

Claude Code itself knows a background worker (`CLAUDE_CODE_SESSION_KIND === "bg"` feeds `bgWorker` into its
kittyGraphics / itermImages checks, binary 2.1.334, the latest on npm, published 2026-12-01) but still sends kitty
pictures there.

## Fix (0.11.1)
`hooks/register.tsx` `seesPictures`: with `CLAUDE_CODE_SESSION_KIND=bg` she is drawn in sextants, forced or not.
`CLAUDE_CODE_FORCE_TERMINAL_IMAGES` does not bring pictures back there: herdr users set it (README), and herdr is
where this was seen. The menu says why (`Phiên chạy ngầm (claude --bg) ...`). Two tests in `tests/dance.test.tsx`.

## Measured
`bg_attach.py <out> 10 8 15`: one background session (fresh home, fake key, kitty env, pictures forced, height 15),
attached 10 times for 8 s each; every record scanned by `apc_scan.py`.

| | 0.11.0 (origin/main 8fe3b5d) | 0.11.1 (this branch) |
|---|---|---|
| attaches with base64 printed as text | 1 of 10 (and 2 of 6 in the earlier session) | 0 of 10 |
| graphics escapes per attach | 17 805 - 18 948 | 0 |
| bytes per 8 s attach | 72 - 77 MB | 0.35 - 0.42 MB |
| sextant glyphs in attach 0 | 0 | 8 759 (she dances) |
| mod log | `pictures: true (TERM xterm-kitty, TERM_PROGRAM -, forced 1)` | `pictures: false (..., forced 1, session bg)` |

The log line shows the real engine's `$.env.get` returns `CLAUDE_CODE_SESSION_KIND` to the mod.

Normal sessions are unchanged (`seesPictures` runs once, `picturesLoad` keeps its answer): `tools/smoke.py
--fresh-home --size 15 --seconds 45`, interleaved, while another job loaded the machine (Rust tests, ~3 cores):

| run | fps walking | gap p99 |
|---|---|---|
| 0.11.0 #1 | 63.5 | 20.1 ms |
| 0.11.1 #1 | 53.1 | 65.0 ms |
| 0.11.0 #2 | 61.1 | 33.2 ms |
| 0.11.1 #2 | 60.9 | 32.3 ms |

Too noisy here to judge p99 (0.11.0 fails it too under the load); CI's four smoke runs on a quiet runner are the
judge.

## Scripts here
- `bg_attach.py`: start Claude with the mod (`--plugin-dir` this checkout) as a background session, attach N times
  in a pty, record each attach, scan it.
- `apc_scan.py`: count graphics escapes in a ptyrun record, the ones cut before their ST, and base64 printed as text.
- `replay.py`, `slow_smoke.py`, `herdr_claude.py`: the earlier session's checks that ruled out herdr and slow readers.

## Open
- The relay bug itself is Claude Code's: worth a report (repro: `bg_attach.py` against 0.11.0) if the person wants.
- Whether Ctrl+L clears the letters in a viewer was not checked.
