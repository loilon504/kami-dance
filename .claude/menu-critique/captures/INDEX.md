# /dance menu captures (kami-dance 0.13.0, Claude Code 2.1.346)

Taken by `../capture.py` in a detached tmux 3.4 on its own socket (`tmux -L kamimenu -f /dev/null`), one fresh
HOME a scenario (onboarding done, folder trusted), `claude --resume <tools/smoke.py's session> --plugin-dir <repo>`,
`tui: fullscreen` unless said. The chat holds one question and a reply with room beside it, so she dances at the
right of the reply. `/dance` is typed, then Enter.

Each capture is `<scenario>-<step>`:
- `.txt`: the pane's text, exactly as the terminal grid holds it.
- `.ansi`: the same with colours and weights (`tmux capture-pane -e`).
- `.png`: `.ansi` drawn by `../render.py` (Maple Mono NF + Noto Sans Symbols 2, 14 px, dark ground; dim = half
  strength). It is a faithful redraw of the cells, not a screenshot of a real terminal window: fonts and exact colours
  of a user's terminal differ.
- `<scenario>.kami.log`: the mod's own log (how it sees the terminal, its language).
- `<scenario>.json`: the scenario's terminal size, environment, settings.

| Scenario | Terminal | Language | Other |
|---|---|---|---|
| en-150 | 150 x 45, plain xterm (no pictures) | en | then Tab x3, Esc, `/dance sideways`, `/dance help` |
| en-130 | 130 x 40, plain xterm | en | |
| en-120 | 120 x 40, plain xterm | en | |
| en-110 | 110 x 40, plain xterm | en | the narrowest dock seen |
| vi-110 | 110 x 40, plain xterm | vi | the narrowest dock, Vietnamese |
| en-105 | 105 x 40, plain xterm | en | the pane has moved to the bottom |
| en-220 | 220 x 50, plain xterm | en | |
| en-100 | 100 x 34, plain xterm | en | |
| en-80 | 80 x 26, plain xterm | en | |
| en-80-tabs | 80 x 26, plain xterm | en | Tab x14: does the bottom panel bring the rest into view? |
| vi-150 | 150 x 45, plain xterm | vi (`LC_ALL=vi_VN.UTF-8`) | |
| vi-220 | 220 x 50, plain xterm | vi | |
| auto-150 | 150 x 45, plain xterm | en | Claude theme `auto` (the only theme under which Background is read) |
| vi-auto-150 | 150 x 45, plain xterm | vi | Claude theme `auto` |
| theme-dark | 150 x 45, plain xterm | en | Claude theme `dark` (not auto) |
| theme-light | 150 x 45, plain xterm | en | Claude theme `light` (not auto) |
| ghostty | 150 x 45, `TERM_PROGRAM=ghostty` | en | a picture terminal: the image itself cannot show in a tmux capture; the menu's words do |
| tmux | 150 x 45, inside tmux (`TMUX` set) | en | Claude refuses pictures, the mod shows Claude's fix |
| reduced | 150 x 45, plain xterm | en | `prefersReducedMotion: true` (Reduce motion in /config) |
| classic | 150 x 45, plain xterm | en | `tui: default` (Claude's classic, not fullscreen, renderer) |
| size3 | 150 x 45, plain xterm | en | height 3 (the smallest); Tab x2 to the minus, Enter: the toast at the end |

Notes on what the captures show:
- A fresh home sets no theme, which Claude Code takes as `dark`: every scenario but auto-150, vi-auto-150 and
  theme-light runs under a non-auto theme, so their Background row is dimmed and its note says "yours is dark".
- `ghostty` claims Ghostty through `TERM_PROGRAM`, but Claude probes the real terminal (tmux here) and refuses: it
  shows the refusal state with Claude's probe text, not a real picture.
- The `⚠ Remote managed settings failed to load (401)` line is the dummy API key, not the mod.
- The narrow layout (each label above its choices, `NARROW_COLS = 40` in `hooks/register.tsx`) was never reached in
  Claude Code 2.1.346: the side dock stays about 45-60 columns down to a 110-column terminal, and from about 105
  columns down Claude moves the pane to the bottom at full width, where the bottom panel's height (not its width)
  is the limit.
- `classic-open`: an earlier try passed `tui: classic`, which 2.1.346 rejects; Claude's settings-fix prompt then took
  the Enter meant for `/dance` and was sent with the dummy key (refused, 401). That capture was deleted.
- The rendered PNGs lose the background colour of cells past a line's last character (capture-pane trims them).

Limits: no real picture is visible in any capture (tmux drops kitty graphics); no mouse; the PNGs are redraws.

## Harden captures (2026-12-12, Claude Code 2.1.346)

- `../captures-f3/`: F3 evidence. `F3-off`, `F3-diffs` (her hidden / on diffs only: no words lost) and `F3-<cols>-nomenu`
  (the chat at dock widths with no menu); `L-150-h4`, `L-150-h12`, `en-150` after the fix (keyed drawing): every frame
  keeps "…terminal window so she".
- `../captures-f10/`: F10 before the fix. `F10-plus3-fine-tNN` shows 6, 6, 5, 5, 7 after three quick presses on +;
  `F10-walk-*` shows the focus kept on the pressed button through the reload. `size3-*`: F39, − stays dim under focus.
- `../captures-harden/`: after the harden fixes. `F10-plus3-fine-tNN` all 7; `F14-refused-*` the refusal under the rows,
  gone at the next press; `F24-close-*` /dance closing with no line; `L-classic-150-h4` the fullscreen note twice, not
  three times; `L-80-h4`, `L-vi-80-h4`, `L-150-h4` the idle Background row; `auto-150` its buttons and note under auto.
- Scenarios `F10-*` write the options to the user's settings (`("user-config", None)`): Claude refuses to write a
  /config row set by `--settings`, which `F14-refused` uses on purpose (the height).

## After colorize, distill, clarify, adapt (2026-12-12, second session)

- `../captures-distill/K-keys-*`: light theme; Down, Down, Right, Tab, Shift+Tab, Up, Left, Left, then the reload a
  save brings, then Down. Focus is the reversed (`ESC[7m`) cell; `../focus.py <file.ansi>` prints the pane with it
  marked `[[...]]`. After the reload, Down goes to the next row (the focus is kept in `$.state`).
- `../captures-clarify/`: the copy pass (C-hidden: Dancer off; tmux, ghostty: the chat line with the tmux steps
  quoted; reduced: Walking `· paused`). Taken before the chat line stopped using newlines: tmux-later there shows
  Claude's mark for a newline.
- `../captures-adapt/D-80x20-*`, `D-vi-80x20-open`: 80 x 20, 4 rows above the prompt; Down x3, x4, x5, then Up x4.
  The notes name the rows out of view and keep to the window.
- `../captures-final/`: the whole path again for the re-critique and re-audit.
- `../captures-polish/`: after the re-critique fixes: auto-150 (what is set in the terminal's own colour),
  F14-refused (the --settings refusal in words), C-hidden, vi-150, en-80. Note: `size3` and `F14-refused` step names
  predate Tab moving row to row, so their focus lands one row off from their names.
