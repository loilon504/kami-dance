# README for 0.12.0: a 60 fps demo, details brought up to date

Branch `readme-0.12` (from `origin/main` baf359f). Task: the README's demo (`docs/demo.gif`, PR #3) was filmed on
0.9.0, when she danced in place at 12 drawings a second, and the user-facing parts of the README had not followed
0.10 to 0.12. Done when the demo shows 0.12.0 as smooth as it is, and the README's details are true of 0.12.0.

Scripts here (`.claude/readme/`), scratch output in `.claude/work/readme/` (git-excluded, as `.claude/work/` is).

## The old demo
`docs/demo.gif`: 1084 x 752, 350 frames of 40 ms (25 a second), 14 s, 2.75 MB. Filmed through XWayland
(x11grab); `.claude/notes-60fps.md` in 8bfca51 measured that path at ~25 fps at most (no DRI3: software GL). The
session it used (greet.py) was not kept; `demo_run.py` rebuilds it from the old GIF's frames.

## Filming (`make_demo.sh`)
- `film.py` opens Ghostty 1.4.0 (snap) with `--config-default-files=false`: Ghostty's defaults (dark, #282c34),
  as in the old GIF, not the user's light theme. 108 x 34 cells.
- `demo_run.py` paints every cell magenta and waits; `film.py` takes one still of the monitor through Mutter, finds
  the magenta box, deletes the still, and films only that box. Then claude starts on the greet.py session (fresh
  HOME, as `tools/smoke.py --fresh-home`), in a pty that records every byte (ptyrun format) and types the keys.
- `--permission-mode manual`: without it, ~15 s in, Claude 2.1.337 shows "Switched to Manual because your
  organization's settings didn't load" (the fake key) over the footer.
- Scrolling: SGR mouse wheel reports (`\x1b[<64;50;12M` up, `65` down), six 0.1 s apart, at 11 s and 15 s.
- `screencast.py`: `org.gnome.Mutter.ScreenCast` RecordArea, cursor hidden, no dialog (GNOME 46), then
  `pipewiresrc ! videoconvert ! avenc_huffyuv ! matroskamux` (lossless, Mutter's timestamps). ffvhuff would not link
  to matroskamux.
- `encode.py`: 60 a second from the film, Pillow's WebPAnimEncoder (it merges repeated frames into one longer
  frame), quality 95, method 6, key frames every 30 to 60.

## Measured (this machine: i7-1355U, Iris Xe, GNOME 46 Wayland, 1920 x 1200 at 59.88 Hz)
The shipped `docs/demo.webp` is from `make_demo.sh` (run `final`). A trial run (`t3`, same keys): film 59.6 a
second, sent 62.0 a second, p99 20.5 ms.
| | old GIF | new |
|---|---|---|
| frames a second | 25 | 60 (film: 59.7 frames a second from Mutter in the 15 s shown, gaps p50 17 ms, p99 18 ms, max 33 ms) |
| pictures sent to Ghostty | (0.9.0 in place: 12) | 61.0 a second, p99 21.7 ms, max 33.7 ms (meter.py on demo.bin, the 15 s shown) |
| file | 2.75 MB GIF, 1084 x 752 | 7.1 MB WebP, 1080 x 648, 843 frames: 786 of 16-17 ms, 56 of 33-34 ms, 1 of 50 ms |
The kami log's own pace in that run: 97-98 posts a second, gap p99 13.9-14.8 ms, a frame made in 0.7 ms (p50).
The 33-50 ms frames are holds on screen, kept as long as they were. Not checked what held them; the README's
"limit left" names Claude's garbage collection as one cause.

## Format (user's choice, 2026-12-07: WebP 60 fps)
A GIF frame's delay is in 10 ms steps and browsers slow any delay of 10 ms or less to 100 ms, so a GIF plays 50
frames a second at most. Made both from the same film: GIF 50 fps 7.0 MB (256 colours, bayer dither, drops 1 frame
in 6) and WebP 60 fps 6.9 MB (trial run). The user picked WebP; `docs/demo.gif` goes.
WebP tries: ffmpeg's libwebp_anim at quality 80 (3.4 MB) left trails around her (its sub-frames keep pixels close
to the last frame); Pillow at quality 95 with key frames every 30-60 matches the film (checked against the nearest
film frame; the dark marks by her hand at frame 300 are in the film too).

## README changes
- Intro: 60 frames a second as a real picture, 12 in block characters (`assets/sprites/*.json` fps 12, 418 frames;
  `PICTURE_FPS 60` in hooks/register.tsx).
- Demo: `docs/demo.webp`, caption with Ghostty 1.4.0, kami-dance 0.12.0, Claude Code 2.1.337.
- Background session: says the block characters are because of the cut pictures (0.11.1), not that they still show.
- Requirements: disk. Measured from this machine's install of 0.12.0: `~/.claude/plugins/marketplaces/kami-dance`
  is a shallow clone, .git 266 MB + 284 MB checked out; `~/.claude/plugins/cache/kami-dance/kami-dance/0.12.0`
  284 MB; `assets/rows` 268 MB.
- For mod developers: how the demo is made (this folder's commit).
