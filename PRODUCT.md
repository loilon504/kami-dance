# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

The web surfaces are the README on GitHub and the explainer report pages. The mod's own interface (the `/dance` menu
and the lines the mod writes in the chat) is a terminal surface inside Claude Code, built from Claude Code's
`Box`/`Text` components in `hooks/register.tsx`; web guidance does not apply to it as is (see Capabilities and
Constraints).

## Users

Claude Code users who love anime and want a dancer beside their chat for the fun of it. They run the Claude Code CLI
in fullscreen mode in their own terminal (Ghostty, kitty, herdr, Windows Terminal, ...), on Linux, Windows or macOS,
and meet kami-dance first through its README.

Report pages have two readers: the owner (personal technical records, in Vietnamese) and outsiders who want to see
how the mod works, including people writing their own Claude Code mods (public pages, in English).

## Product Purpose

kami-dance is a Claude Code mod: the dancing girl from the music video "Shukusei!! Loli Kami Requiem" lives in the
chat. She stands in the empty space to the right of messages and on the green and red rows of a diff, walks back and
forth on a small stand, and scrolls with the text. `/dance` opens her settings.

Success, as the owner defines it:

- As smooth as possible: 60 frames a second as a real picture, the slowest 1% of frames 16 ms apart or less.
- A showcase of what a Claude Code mod can do.
- Fun for the owner.

Install counts and stars are not a goal.

## Positioning

She is a real picture at 60 frames a second, sent in step with each of Claude's redraws (`hooks/pulse.tsx`), from
frames drawn ahead of time: the music video's 418 drawings (12 a second) upscaled and filled out to 2090 frames with
RIFE and, on the six turns, ToonCrafter. Nothing is compressed while running. Where a terminal cannot draw pictures
she is drawn with sextant block characters at the video's 12, and the mod says why and what to fix. Smoothness is
measured, not claimed: `tools/smoke.py` and `tools/meter.py` count frames per second and the slowest 1% gap, and CI
fails below 58 frames a second.

## Operating Context

- Needs the latest Claude Code CLI and its fullscreen mode (`/tui fullscreen`); about 860 MB of disk.
- Installed with `claude plugin marketplace add loilon504/kami-dance`, then `claude plugin install kami-dance@kami-dance`.
- Terminals: Ghostty and kitty draw her as a real picture; herdr does after
  `env.CLAUDE_CODE_FORCE_TERMINAL_IMAGES = "1"` in `~/.claude/settings.json` (reported as anthropics/claude-code#112311);
  other terminals (Windows Terminal, ...) and every background session (`claude --bg` / `claude attach`) get block
  characters.
- Claude's light and dark themes: under `auto` the mod cannot tell the terminal's background, so the user picks it.
- The `/dance` menu: ↑ ↓ (or Tab) move from setting to setting, ← → change one, a click picks any choice, Esc or
  `/dance` closes. Beside the rows (under them where the dock is narrow): a preview of her at the chosen height on
  her stand; under them, how she is drawn here with a Check line (does Claude accept her pictures here) and a
  Smoothness line (frames a second, slowest 1% gap, time to make a frame).
- Troubleshooting runs through the chat line that starts with `kami-dance` and the `KAMI_DANCE_LOG` file.
- Moving pictures need a graphics card; without one (for example WSL) the user turns real pictures off or hides her.

## Capabilities and Constraints

- Settings (each a `userConfig` entry in `.claude-plugin/plugin.json`, saved for every later session, each change
  reloads the mod). The `/dance` menu's choices are the same words as `/config`'s: Dancer on/off; Height 3 to 15
  rows; Pictures auto/off; Dances in all/messages/diffs; Walking on/off; Terminal light/dark (the terminal's
  background, for a diff's colours under the auto theme). Quick commands: `/dance on`, `/dance off`, `/dance 12`,
  `/dance on 12`.
- Terminal surface: monospaced cells, `Box`/`Text` layout, foreground and background colours, bold and dim; no
  pointer. Her spots need empty room (13 rows at height 12: 12 for her, 1 for the stand).
- README surface: GitHub-flavoured Markdown as GitHub renders it (no custom CSS). The demo is an animated WebP
  (`docs/demo.webp`) because a GIF plays 50 frames a second at most. GitHub keeps `<picture>` with `<source media>`,
  so a still serves reduced motion and a crop serves screens 600 px wide or less.
- Report pages: single self-contained HTML files (fonts embedded), as in
  `../kami-dance-report/kami-dance-0.9.html`.
- Limit left: Claude collects garbage once a second (8 to 30 ms on the test machines) and no frame is sent then; a
  smaller picture does not help.
- Terminology: "real picture" (`Ảnh thật`) versus "block characters" / "sextant"; "stand"; "spot"; "diff".
- The menu's language follows the user's (0.13.0): English by default, Vietnamese where Claude's `language` setting
  names Vietnamese or, with none set, the locale (`LANGUAGE`, `LC_ALL`, `LC_MESSAGES`, `LANG`) does. The same six
  settings are in `/config` in English (`plugin.json` titles); the menu's shorter names sit beside them in the
  README's Usage table.

## Brand Commitments

- Name `kami-dance`; author `loilon504`; a mod for Claude Code.
- Fan work: pages say plainly that kami-dance is a non-commercial fan work, and credit the creators of
  "Shukusei!! Loli Kami Requiem". Names and links come from the video's own credits (the YouTube description of
  `Ci_zad39Uhw`, as the README's Credits list them); never invent them, and never imply an official tie to the
  video's creators or to Anthropic.
- Voice seen in the README and menu (recorded from the repo, not yet confirmed as binding): plain words, short
  sentences, and numbers given with the conditions they were measured under (terminal, versions, height, theme).

## Evidence on Hand

- `docs/demo.webp`: a real Ghostty 1.4.0 window on Linux (Wayland), kami-dance 0.12.0, Claude Code 2.1.337, height 12,
  dark theme, filmed at 60 frames a second; she walks beside a reply. `docs/demo-still.webp` (a frame of it) and
  `docs/demo-phone.webp` (her corner) come from the same film.
- `docs/blocks.webp`: her in block characters, Ghostty 1.4.0 with Real pictures off, kami-dance 0.12.0, Claude Code
  2.1.345, height 12.
- The MV creators' names and links, from the video's own credits (README, Credits).
- `assets/png` (418 source frames), `assets/rows` (packed frames, 1x 168 x 192 and 2x 336 x 384), `assets/sprites`
  (block-character drawings), `assets/times.json`.
- Measurement tools and CI: `tools/smoke.py`, `tools/meter.py`, `tools/smoothness.py`, `.github/workflows/ci.yml`
  (Ubuntu).
- `../kami-dance-report/kami-dance-0.9.html`: a Vietnamese report on 0.9.0 on a laptop (CPU and frame measurements).
- `docs/mac-checklist.md`: the Mac test checklist; its results table is still empty.

Absent, and not to be fabricated: macOS measurements, a recording of her on a diff (filmed on 0.12.1, but thin
lines crossed her where the diff's rows change colour; 0.13.0 removes the cause and has not been filmed), a LICENSE file, install or star counts, user quotes or
testimonials.

## Product Principles

1. Smoothness is the product. A change that costs frames is a regression, and every smoothness claim comes with its
   measurement and conditions.
2. She is the showpiece; everything else serves her. Menus, README and pages get out of her way.
3. Degrade honestly. Real picture where the terminal allows it, block characters otherwise, and always say why and
   what to fix.
4. Show with proof. A demo is a real recording, a number is a real measurement; nothing staged.
5. Credit the source. She comes from someone else's work, and every public surface says so.
