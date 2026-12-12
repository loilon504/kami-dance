# README after the Impeccable critique

Branch `readme-critique` (from `product-context`, which adds PRODUCT.md; both rebased onto `main` 82787f5, 0.12.1).
Task: fix all 43 findings of the critique of README.md (`.impeccable/critique/2026-12-11T04-26-41Z__readme-md.md`,
25/40), then critique again: 30/40 with 27 findings (`2026-12-11T08-02-30Z__readme-md.md`), all fixed in a second
round; a third critique gave 29/40 with 15 (`2026-12-11T08-21-39Z__readme-md.md`), the README's part of them fixed in
a third round; a fourth gave 28/40 with 18 (`2026-12-11T08-58-05Z__readme-md.md`), 12 of them in the README (fixed) and
6 in the mod's code (left for their own change: the English menu, tmux in `seesPictures`, the mod's tmux line, the
seams on a diff, reduced motion in the mod). Each critique was a fresh pair of assessors, so the scores moved with
what each weighed; the detector's author-fixable findings went from 14 (critique 2) to 0 (critique 4).

Branch `mod-critique-fixes` (on `readme-critique`) makes those six in the mod, 0.13.0 (f839140), and brings the
README and PRODUCT.md along; a fifth critique judges both. The fifth (`2026-12-11T09-39-58Z__readme-md.md`) gave 29/40, 0 P0,
0 P1, 9 P2, 31 P3 (25 README, 17 mod); a sixth round fixes them but F3 (filming her on a diff, which takes the screen).

## Smoothness, measured for the README (0.13.0)
`ANTHROPIC_API_KEY=dummy-not-a-key python3 -I tools/smoke.py --size N --seconds 30 --fresh-home` (a fresh home, a
pty that says kitty, nothing asked of the model), Claude Code 2.1.345, Linux, Intel i7-1355U (12 threads), 2026-12-11:

| Height | Walking: frames a second | gap p50 / p99 / max | CPU cores | bytes a second |
|---|---|---|---|---|
| 12 | 63.9 (718 frames, 11.2 s) | 15.7 / 16.8 / 18.3 ms | 0.289 | 10.4 M |
| 7 | 64.1 (523 frames, 8.1 s) | 15.6 / 16.4 / 16.9 ms | 0.171 | 3.9 M |

Measured where the bytes reach the terminal (a pty), not on a screen.

## Facts checked for the new text
- MV credits: the YouTube description of https://www.youtube.com/watch?v=Ci_zad39Uhw (oEmbed: channel しぐれうい,
  https://www.youtube.com/@ui_shig; title 【オリジナル楽曲】粛聖!! ロリ神レクイエム☆ / しぐれうい（9さい）
  【IOSYS（まろん&D.watt）】): Vocal しぐれうい（9さい）; Words まろん（IOSYS）, twitter.com/maron47; Music & Arrange &
  MIX D.watt（IOSYS）, twitter.com/wattchan; Illust & Animation ががめ, twitter.com/utsugame; Illust しぐれうい; Movie
  鬼灯わらべ; Narration 犬山たまき; 2022.5.25 release, 1st album まだ雨はやまない. Romanised names as in English
  Wikipedia (Gagame, Warabe Hōzuki, Tamaki Inuyama). MV published 2023-09-10 (Wikipedia).
- Sextants in Windows Terminal's font: Cascadia Mono and Cascadia Code v2407.24 (latest release, 2024-11-27) map all
  60 of U+1FB00-1FB3B (fontTools cmap). The release notes say Cascadia ships with Windows Terminal. Cascadia Mono
  2404.23 (released 2024-04-30) maps all 60 too, and 2111.01 none, so "since its April 2024 release" holds.
- `--scope user` is `claude plugin install`'s default (2.1.345 `--help`), so the install line drops it.
- CI pinned Claude Code 2.1.332 until main's 02decf1, and pins 2.1.345 now; the demo was filmed on 2.1.337. 2.1.332
  stays the floor: the code's notes date its layout rules to 2.1.332 (`register.tsx` 13, 495).
- Disk after installing 0.12.1 (2.1.345): installed copy 293 MB, marketplace 567 MB of which 275 MB is its shallow git
  data (the download), `assets/rows` 273 MB.
- tmux: `allow-passthrough` came in tmux 3.3 (tmux CHANGES, "CHANGES FROM 3.2a TO 3.3"). Claude Code 2.1.345's own
  message: images inside tmux need tmux 3.3 or later, kitty 0.28+, Ghostty or iTerm2 3.5+ outside, `tmux set -g
  allow-passthrough on` and `tmux set -g focus-events on`, detach and attach again, then restart Claude Code. The
  mod's own tmux fix (`pictureFix`, `register.tsx` ~983) still says to reopen tmux.
- `/tui fullscreen` "restarts and resumes your session"; `/tui classic` goes back (both are 2.1.345's own words).
- Defaults and the English titles of the six settings: `.claude-plugin/plugin.json` `userConfig`.
- CI's `--max-p99 25` came in 6ac33fe with no reason written down, so the README only says it is looser than 16 ms.
- GitHub keeps `<picture><source media="(prefers-reduced-motion: reduce)" srcset="relative/path">` and rewrites the
  srcset to `/owner/repo/raw/main/...` (seen on github.com/847850277/postman-gpui and amalshaji/portr).
- The herdr settings step was run on throwaway home folders each time it changed; the current version's results are
  under "The herdr script (third version)" below.

## Pictures (`make_media.sh`)
`demo_run.py` takes `KAMI_FILM_OPTIONS`, more of the mod's settings as JSON (`{"pictures": "off"}`); `encode.py` takes
`--crop W:H:X:Y`.
| file | from | size |
|---|---|---|
| docs/demo-still.webp | the 0.12.0 demo film at 9.5 s, 1080 x 648 | 53 KB |
| docs/demo-phone.webp | the same film, 3.5 to 7.5 s, her corner 430 x 336 | 1.3 MB |
| docs/blocks.webp | a new film: Ghostty 1.4.0, Claude Code 2.1.345, height 12, Real pictures off, 2.0 to 10.5 s | 276 KB |
| docs/demo-phone-still.webp | the demo film at 9.5 s, her corner (reduced motion) | 9 KB |
| docs/blocks-still.webp | the blocks film at 5.0 s, her corner (reduced motion) | 6 KB |

## Her on a diff: seams (fixed in 0.13.0, not filmed since)
`KAMI_FILM_OPTIONS='{"places": "diffs"}' python3 -I film.py . 12 <dir> 10` films her on a diff (0.12.1, Claude Code
2.1.345, Ghostty 1.4.0). Across her picture, thin lines show where the diff's rows change colour: at the top of the red
rows and where red meets green (`diff-seams.png`, from 9.5 s). They stay put frame after frame, so they are drawn, not
a capture tear. The README doesn't show her on a diff until that is fixed.

The cause, from the sources: Claude Code 2.1.345 places pictures by Unicode placeholders (`a=T,U=1` in its binary),
and Ghostty 1.4.0 (tag commit 2026-10-27) fits such a placement into its cells keeping the picture's shape, centred
(`src/terminal/kitty/graphics_unicode.zig` lines 70-105); a direct placement with `c` and `r` is stretched instead
(`graphics_storage.zig` ~2130). Each strip was drawn for 1:2 cells, so in taller cells it is fitted by its width and
the box's ground shows above and below it. 0.13.0 draws each strip in the shape of its box in the cells the terminal
reports (`cellPixels`, `fitCells` in `register.tsx`). Ground showing at a 2-row strip, by Ghostty's arithmetic:

| Height, cells | 0.12.1 | 0.13.0 |
|---|---|---|
| 12, 10 x 22 | 4.1 px | 0.00 px |
| 7, 10 x 22 | 4.8 px | 0.26 px |
| 4, 9 x 20 | 4.1 px | 0.00 px |
| 12, 10 x 20 (1:2) | 0.1 px | 0.24 px |

Tests (`tests/dance.test.tsx`) check each strip's inset under 0.5 px in 10 x 22 and 11 x 20 cells, and over 1 px
with no cell size (the 1:2 drawing). Not filmed: filming takes the whole screen, which the person was using.

## 0.13.0 in a real Claude Code (2.1.345), off screen
Run in a detached tmux on its own socket (`tmux -L kamitest`), `claude --plugin-dir kami-dance` from a folder already
trusted, the installed copy turned off with `--settings`; nothing sent to the model:
- `/dance` opens the menu in English (locale `C.UTF-8`, no `language` set: the log says `language en`).
- With `prefersReducedMotion` (Reduce motion in `/config`) on and block characters, the menu's look at her posts
  `still`: the log says `motion reduced: she holds drawing 1603`; with it off, no such line.
- Inside tmux (allow-passthrough off) the mod asks Claude, which refuses with its own steps: `the Image draws its alt
  here: tmux does not know which terminal is outside it, so Claude Code draws no images here: attach tmux from kitty
  0.28 or later, Ghostty, or iTerm2 3.5 or later, run ...`; she is drawn in block characters, and the chat and the
  menu say so.
- The menu in a 150-column window's dock is about 28 columns wide: the English labels wrap there as the Vietnamese did.
- With `LC_ALL=vi_VN.UTF-8` the log says `language vi` and the menu reads `Cô bé ● hiện ○ ẩn`, `Cao`, `Ảnh thật`; with
  `LANG=vi_VN.UTF-8` alone it stays English on this machine, whose `LC_ALL=C.UTF-8` comes first, as POSIX has it.

## Inside tmux (checked; the mod asks Claude there since 0.13.0)
A tmux 3.4 pane started from `TERM_PROGRAM=ghostty TERM=xterm-ghostty KITTY_WINDOW_ID=7` sees `TERM=tmux-256color`,
`TERM_PROGRAM=tmux`, `KITTY_WINDOW_ID=7`. `seesPictures` (`register.tsx` ~829) knows tmux by none of them, so behind
tmux only kitty (through `KITTY_WINDOW_ID`) gets a real picture; Ghostty and iTerm2 get block characters. Untested end
to end. A code fix: treat `TERM_PROGRAM=tmux` as "ask the engine", whose refusal already carries `tmux-passthrough`.

## Filming the menu: not done
A film of `/dance` (`--key '4:/dance' --key '5:\r'`) caught other windows on the desktop once the person at it
switched windows, so it was deleted unseen past that point. Film the menu only while nobody uses the screen.

## The herdr script (third version)
Backs up only on the first run (`settings.json.bak` is kept), copies in Python after the JSON check. Run on throwaway
homes: existing file (keys kept, backup made), second run (first backup kept), no file and empty file (created, no
backup), invalid JSON (exit 1, file unchanged, no backup), restore with `mv` (original back).

## Block characters: 12 drawings a second, measured (0.13.0)
`blocks.webp` (filmed with 0.12.0) has 10.9 new frames a second, mostly 100 ms apart. The cause was in
`hooks/dancer.tsx`: `surface.every(Math.round(1000 / 12))` (83 ms) on Claude's frame clock lands on the frame after,
6 frames (100 ms) out of 5, so drawings came late and some were skipped (the drawing is picked by the clock). Now the
callback looks every frame (`every(8)`, as pulse.tsx) and redraws only when the drawing changes.

`tools/smoke.py --terminal plain --size 12 --seconds 25 --fresh-home`, Claude Code 2.1.346, the same laptop,
2026-12-12; bursts of sextant output (reads within 8 ms grouped) after 5 s, so walking steps count too:

| Run | Bursts a second | Most gaps | CPU cores | bytes a second |
|---|---|---|---|---|
| before, 1 | 11.13 | 88-103 ms (137 of 221) | 0.205 | 33.0 K |
| before, 2 | 11.68 | 88-103 ms (135 of 233) | 0.212 | 34.7 K |
| after, 1 | 13.31 | 72-87 ms (155 of 265) | 0.290 | 40.0 K |
| after, 2 | 12.56 | 72-87 ms (140 of 250) | 0.190 | 36.3 K |

CPU varies run to run as much as between the two; no cost seen.
