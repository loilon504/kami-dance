# kami-dance

The dancing girl from Shigure Ui's music video "Shukusei!! Loli Kami Requiem☆" lives in your Claude Code chat. She
dances in the empty space to the right of Claude's replies and on the green and red rows of a diff, walks back and
forth on a small stand, and scrolls with the text. kami-dance is a mod for Claude Code: an unofficial, non-commercial
fan work.

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce) and (max-width: 600px)" srcset="docs/demo-phone-still.webp">
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/demo-still.webp">
    <source media="(max-width: 600px)" srcset="docs/demo-phone.webp">
    <img src="docs/demo.webp" alt="kami-dance in a Claude Code session: the girl dances at 60 frames a second and walks beside Claude's reply, and scrolls with the text" width="900">
  </picture>
</p>

<p align="center"><sub>She walks beside a reply in a real Ghostty 1.4.0 window on Linux · kami-dance 0.12.0 ·
Claude Code 2.1.337 · height 12 · dark theme · filmed at 60 frames a second, about 57 of them new each
second</sub></p>

<p align="center"><a href="#install">Install in three steps</a> · Claude Code 2.1.332 or later, in fullscreen mode ·
about 860 MB of disk</p>

## Picture or block characters

In a terminal that can draw pictures she is a real picture, a new one each time Claude redraws the screen, about 60
times a second ([as measured](#measuring-smoothness)). The music video has 12 drawings a second; the frames between
them were made ahead of time ([her 60 frames a second](#her-60-frames-a-second)). Every other terminal draws her with
block characters, at the video's 12 drawings a&nbsp;second:

| Terminal | She is drawn as |
|---|---|
| [Ghostty, kitty](#ghostty-and-kitty) | a real picture (filmed in Ghostty on Linux; on a Mac expected, not yet tested) |
| [iTerm2](#iterm2) 3.5 or later (macOS) | a real picture, expected but not yet tested |
| [herdr](#herdr) | a real picture, after one setting |
| Inside [tmux](#tmux) | from kitty, Ghostty or iTerm2, a real picture after two tmux settings, expected but not yet tested |
| [Windows Terminal](#windows-terminal), GNOME Terminal, VS Code and the rest | block characters |
| A [background session](#in-a-background-session) (`claude --bg`), in any terminal | block characters |

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/picture-phone-still.webp">
    <source media="(max-width: 600px)" srcset="docs/picture-phone-still.webp">
    <img src="docs/picture-phone.webp" alt="She dances as a real picture beside the end of Claude's reply" width="400">
  </picture>
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/blocks-still.webp">
    <img src="docs/blocks.webp" alt="The same spot in block characters: a blockier version of her, dancing beside the end of Claude's reply" width="400">
  </picture>
</p>

<p align="center"><sub>The same spot as a real picture (Claude Code 2.1.337) and in block characters, with Pictures
off (Claude Code 2.1.345). Both in Ghostty 1.4.0, kami-dance 0.12.0, height 12. How the blocks look depends on the
terminal's font.</sub></p>

## Requirements

- Claude Code 2.1.332 or later (CI tests 2.1.345). `claude update` gets the latest.
- Claude Code's fullscreen mode ([step 2](#2-turn-on-fullscreen) turns it on).
- About 860 MB of disk for her 2090 pictures (a 275 MB download), even in terminals that only draw her with block
  characters. Uninstalling frees it ([how to uninstall](#update-and-uninstall)).

## Install

The same commands on Linux, macOS and Windows (PowerShell). Claude Code installs mods as plugins,
so the commands say `plugin`.

### 1. Install the mod

```sh
claude update
claude plugin marketplace add loilon504/kami-dance
```

Then install it: `kami-dance@kami-dance` is the mod kami-dance from the marketplace of the same name. If your
terminal's background is dark, as Ghostty, kitty, iTerm2 and Windows Terminal start:

```sh
claude plugin install --config autoTheme=dark --config size=12 kami-dance@kami-dance
```

If it is light:

```sh
claude plugin install --config size=12 kami-dance@kami-dance
```

`size=12` makes her 12 rows tall (4 without it). `autoTheme=dark` makes the cells around her in a diff dark
([why a diff needs it](#themes)); it matters only under Claude's `auto` theme. `/dance` changes both later.

### 2. Turn on fullscreen

Start `claude` and type:

```
/tui fullscreen
```

Claude restarts and resumes your session, and stays in fullscreen from then on. `/tui classic` goes back.

### 3. See her

Ask Claude for something with a long answer, for example `list 20 steps to make a pot of tea, one per line`. She
appears to the right of the reply where 13 lines in a row are short enough to leave room for her: 12 for her at
height 12, and 1 for her stand. The smaller she is, the more often she fits: type `/dance 6` to make her 6 rows tall.

If she doesn't appear, see [She doesn't appear](#she-doesnt-appear).

## Notes for your terminal

### Ghostty and kitty

Nothing more to do. Moving pictures need a graphics card: Ghostty without one (for example under WSL) uses a lot of
CPU. There, type `/dance` and set Pictures to `off` so she is drawn with block characters, or
hide her with `/dance off`.

### iTerm2

iTerm2 3.5 or later should draw her as a real picture, and so should Ghostty and kitty on a Mac, but none of them has
been tried on a Mac yet ([the checklist for it](docs/mac-checklist.md), in Vietnamese). The commands are the same as
on Linux. Type `/dance`: the line under the menu says what Claude does in your terminal.

### herdr

herdr can draw pictures, but Claude Code doesn't know it yet ([anthropics/claude-code#112311](https://github.com/anthropics/claude-code/issues/112311)),
so it won't draw them there until you turn them on, once, in `~/.claude/settings.json`. Skip this if you don't use
herdr: the setting tells Claude to send pictures in every terminal without checking whether it can draw them, so in
one that can't (VS Code, GNOME Terminal) you may see nothing where she should be. If that happens, delete the line
again, or set Pictures to `off` in `/dance`.

By hand: add `"CLAUDE_CODE_FORCE_TERMINAL_IMAGES": "1"` to the file's `"env"` section, with a comma between it and the
line before. With no `"env"` section, add `"env": { "CLAUDE_CODE_FORCE_TERMINAL_IMAGES": "1" }` at the top level. With
no file, or an empty one, the whole file is:

```json
{ "env": { "CLAUDE_CODE_FORCE_TERMINAL_IMAGES": "1" } }
```

<details>
<summary>Or let a script add it</summary>

It keeps every other setting (the file is re-indented), saves the file as it was before the first run as
`settings.json.kami-dance.bak`, and if the file isn't valid JSON it stops and changes nothing:

```sh
python3 - <<'EOF'
import json, os, shutil, sys
path = os.path.expanduser("~/.claude/settings.json")
text = open(path, encoding="utf8").read() if os.path.exists(path) else ""
try:
    settings = json.loads(text) if text.strip() else {}
except ValueError:
    sys.exit(path + " is not valid JSON, so nothing was changed")
if text and not os.path.exists(path + ".kami-dance.bak"):
    shutil.copy2(path, path + ".kami-dance.bak")
settings.setdefault("env", {})["CLAUDE_CODE_FORCE_TERMINAL_IMAGES"] = "1"
json.dump(settings, open(path, "w", encoding="utf8"), indent=2, ensure_ascii=False)
print("Added CLAUDE_CODE_FORCE_TERMINAL_IMAGES to " + path)
EOF
```

To put the old file back: `mv ~/.claude/settings.json.kami-dance.bak ~/.claude/settings.json`.

</details>

Then restart Claude, and run `claude` as usual, inside herdr or straight in Ghostty. Until you do, she still dances in
block characters, and the mod writes in the chat the line to add. It has to be in `~/.claude/settings.json`: an alias,
or a mod setting the variable while Claude runs, does not work. To undo, delete the line from the `"env"` section.

### tmux

Inside tmux, Claude Code draws pictures only where tmux passes them on to the terminal outside it: kitty 0.28 or
later, Ghostty, or iTerm2 3.5 or later, with tmux 3.3 or later. That list is Claude Code 2.1.345's own; nobody has
tried her this way yet. First note what the two settings are now, to put them back later:

```sh
tmux show -g allow-passthrough
tmux show -g focus-events
```

Then, inside tmux,&nbsp;run:

```sh
tmux set -g allow-passthrough on
tmux set -g focus-events on
```

Then detach and attach tmux again, and restart Claude. To keep the two settings, add them to `~/.tmux.conf`:

```
set -g allow-passthrough on
set -g focus-events on
```

Until then she is block characters, and the mod writes these steps in the chat and in the menu. To undo, set the two back to the values you noted with `tmux set -g`, and delete the lines from
`~/.tmux.conf`.

### Windows Terminal

She is drawn with sextant block characters (each text cell split into six dots). Cascadia Mono, the font that comes
with Windows Terminal, has had all 60 of them since its April 2024 release (2404.23). If you see boxes or question
marks instead of her, your font lacks them: in Windows Terminal's Settings, under Profiles, Defaults, Appearance, set
Font face to Cascadia Mono. Still boxes? Your Cascadia is older: install the current one from
[its releases](https://github.com/microsoft/cascadia-code/releases). Or hide her with `/dance off`.

## Usage

Type `/dance` to open her settings, and `/dance` again (or Esc) to close them. ↑ and ↓ (or Tab) move from setting
to setting, ← and → change the one you are on, and a click picks any choice. In Claude Code 2.1.346, in fullscreen
from 110 columns, the menu opens beside the chat; in a narrower terminal it sits above the prompt. Beside the chat,
in a terminal that draws her with block characters, it looks like this, with her dancing at the right of the rows on
her pink stand:

```text
Dancer      ● on  ○ off
Height      [ − ] 4 rows [ + ] (3 to 15)
Pictures    ● auto  ○ off  · blocks
Dances in   ● all  ○ messages  ○ diffs
Walking     ● on  ○ off
Terminal    only under the auto theme

↑↓ move · ←→ change · Esc closes
This terminal (xterm-256color) doesn't draw pictures: she is
drawn in block characters (sextants). Ghostty, kitty and
iTerm2 3.5 or later draw her as a picture; herdr does too with
CLAUDE_CODE_FORCE_TERMINAL_IMAGES=1.
Saved for every later session; each change reloads the mod.
```

Beside a row's choices, a dim tag says what she is where it differs from what is set: `· blocks` or `· real picture`
under Pictures, `· paused` under Walking while Reduce motion holds her still. Above the prompt the rows, her (when she
fits) and one short line sit side by side; where there is room for only some of the rows, that line starts with the
ones out of view (`↓ Walking, Terminal`), and ↑ ↓ bring them in.

The menu and the mod's notes are in English, or in Vietnamese when Claude's Language setting is Vietnamese (with none
set, when your locale is: the first of `LANGUAGE`, `LC_ALL`, `LC_MESSAGES` and `LANG` that is set, such as
`vi_VN.UTF-8`). The same six settings are in `/config`, under longer names, with the same choices:

| In the `/dance` menu | In `/config` | Choices | Default |
|---|---|---|---|
| Dancer | Show the dancer | on, off | on |
| Height | Dancer height (rows of text) | 3 to 15 | 4; 12 with the install line |
| Pictures | Real pictures | auto: a real picture where the terminal can draw one; off: always block characters, lighter on the machine | auto |
| Dances in | Where she dances | all: messages and diffs; messages; diffs | all |
| Walking | Walking | on; off: she dances in place | on |
| Terminal | Terminal background (for diffs under the auto theme) | light, dark (used only under the `auto` theme) | light; dark with the dark install line |

Quick commands, without opening the menu:

| Type | Effect |
|---|---|
| `/dance on`, `/dance off` | show, hide her |
| `/dance 12` | 12 rows tall (3 to 15) |
| `/dance on 12` | both |

Every setting is saved and used in all later sessions. Each change reloads the mod. With Reduce motion on in
`/config` (a Claude Code setting), she stands still on one drawing and doesn't&nbsp;walk.

### Themes

The background behind her in a diff is made for Claude's light and dark themes. Under the `auto` theme the mod can't
tell whether the terminal's background is light or dark, so it goes by the Terminal setting (the dark install line
sets dark). Under the colorblind-friendly and ANSI-only themes the mod doesn't know the diff's colours, so in a
diff she dances only beside the rows it leaves uncoloured.

### The lines under the menu

She dances beside the rows at the chosen height. Under the keys, one line says how she is drawn here and what to do.

<details>
<summary>What each line says</summary>

| The line starts with | It means | What to do |
|---|---|---|
| `This terminal draws pictures` | she is a real picture; it ends with a check that Claude took it | nothing |
| `Inside tmux` | a real picture where tmux passes it on | if she is block characters, the [tmux settings](#tmux) |
| `Pictures are forced on` | the [herdr setting](#herdr) is on, in a terminal the mod doesn't know | if she doesn't show, set Pictures to `off` |
| `Pictures off` | you chose block characters | set Pictures to `auto` for a real picture |
| `This terminal (…) doesn't draw pictures` | it names the terminal it saw | [terminals that draw pictures](#picture-or-block-characters) |
| `Started with claude --bg` | a background session | nothing: [why a background session can't](#in-a-background-session) |
| `Claude doesn't draw pictures here` | Claude refused pictures; the fix follows | [the fixes](#she-is-block-characters) |
| `Claude isn't in fullscreen mode` | she can't dance at all | type `/tui fullscreen` |
| `She is hidden` | Dancer is `off`: no look at her, the rows that shape her dim | set Dancer to `on` |

</details>

Under her, when she is a real picture and has walked once, Smoothness: how many frames a second the mod handed to
Claude, how far apart the slowest 1% of those were, and how long a frame took to make. 16 ms apart or less is smooth:
every frame Claude draws has a new picture. More says the machine is busy, a reading, not an error. With walking off, with Reduce motion
on (the menu says so instead), or in block characters there is no Smoothness.

## Where she shows up

- To the right of a message, where enough lines in a row leave room for her ([how many&nbsp;lines](#3-see-her)).
- In a diff when Claude edits a file, standing on the green or red background of the added and removed lines (not
  filmed there&nbsp;yet).
- When a long line of text runs right under her, her stand rests on it.
- When her spot scrolls off the screen, she moves to another spot that is in view.

## Troubleshooting

### She doesn't appear

Check these in order:

| Cause | What you see | Fix |
|---|---|---|
| Claude isn't in fullscreen mode | for 8 seconds, once a session, a note: `kami-dance: she only dances in fullscreen mode…` | type `/tui fullscreen` |
| Claude Code is older than 2.1.332 | `claude --version` shows an older number | `claude update` |
| Claude wasn't restarted after installing or updating, or the mod is off | `/dance` is not a command | restart Claude. Still not? [Is it enabled?](#is-it-enabled) |
| She is hidden | in `/dance`, Dancer is set to `off` | `/dance on` |
| She dances in diffs only | in `/dance`, Dances in is set to `diffs` | set Dances in to `all` |
| Claude's theme is colorblind-friendly or ANSI-only | no dancer on a diff's coloured rows | the [Themes](#themes) note |
| No reply leaves enough room | short replies, no dancer | ask for a longer answer, or make her smaller: `/dance 6` |
| The window is very narrow | no dancer in a narrow window or split pane: under 31 columns at height 12, under 21 at height 6 | widen the window, or `/dance 6` |

#### Is it enabled?

`claude plugin list` shows whether kami-dance is installed and enabled. To turn it on:

```sh
claude plugin enable kami-dance@kami-dance
```

### She is block characters

Type `/dance`: the line under the menu says why ([what each line under the menu says](#the-lines-under-the-menu)).
When Claude won't draw pictures, the mod also writes one line in the chat, starting with `kami-dance:`, and the same
fix ends the menu's line:

| The fix starts with | What to do |
|---|---|
| `Claude doesn't know yet that herdr draws pictures` | In herdr: add the setting in [herdr](#herdr), then restart Claude. |
| `In tmux`, or `Claude says:` and mentions tmux | In tmux: the two settings in [tmux](#tmux). |
| `In iTerm2` | Update iTerm2 to 3.5 or later, then restart Claude. |
| `Claude says:` | Claude's own reason follows. If it doesn't say what to do, [open an issue](https://github.com/loilon504/kami-dance/issues) with that line and [the log](#still-stuck). |

#### In a background session

In a background session (`claude --bg`, watched with `claude attach`) she is drawn with block characters in every
terminal: attaching to a background session (Claude Code 2.1.334) can join a picture halfway, and the picture's data
would then show up in the chat as a line of random letters.

### She stands still

She dances in place and never walks: Walking is off in `/dance`. She holds one drawing and doesn't dance at all: Reduce
motion is on in `/config`, and the `/dance` menu says so. Both are choices, not faults.

### Still stuck

Start Claude with the mod's log turned on, then read that file:

```sh
# Linux, macOS
KAMI_DANCE_LOG=/tmp/kami-dance.log claude
```

```powershell
# Windows PowerShell
$env:KAMI_DANCE_LOG = "$env:TEMP\kami-dance.log"; claude
```

In PowerShell the log stays on in that window until you close it or run `Remove-Item Env:KAMI_DANCE_LOG`.

The log records the height loaded, whether each message and diff has a spot for her, where she is standing, each
walk (`walk ...`), and how smooth it was (`pace ...`). If it doesn't explain it,
[open an issue](https://github.com/loilon504/kami-dance/issues) with your OS, terminal, Claude Code version
(`claude --version`) and the log.

## Update and uninstall

Update, then restart Claude:

```sh
claude plugin update kami-dance@kami-dance
```

To hide her for a while, type `/dance off`; to turn the mod off without removing it, run
`claude plugin disable kami-dance@kami-dance`. Claude keeps two copies of the mod: the installed one (293 MB) and the
marketplace's, which it installs from (567 MB with its git data). To uninstall, and free both:

```sh
claude plugin uninstall kami-dance@kami-dance
claude plugin marketplace remove kami-dance
```

If you added `CLAUDE_CODE_FORCE_TERMINAL_IMAGES` for [herdr](#herdr), delete it from `~/.claude/settings.json`.

## For mod developers

Reading the code is welcome; copying it waits for a license ([License](#license)).

### Her 60 frames a second

1. Ahead of time, her 418 drawings are sharpened to twice the pixels and filled out to 2090 frames, and
   `tools/rows.py` deflates each row of each frame on its own and stores its checksums (`assets/rows`). The hooks
   runtime has no compressor, and from 2.1.339 Claude runs a mod's code with no JIT, so nothing may loop over her
   bytes while she runs.
2. `hooks/register.tsx` finds her spots in Claude's layout (empty room beside a message, the rows of a diff) and walks
   her (`hooks/walk.ts`). `$.ui.blit` hands Claude her picture for a spot.
3. `hooks/pulse.tsx` draws nothing: `surface.every(8, …)` runs on its surface's frame clock and calls
   `surface.post`, which Claude delivers at most once a frame, so the mod sends the next picture in step with them. The mod's own clock would not do: each of its ticks goes through Claude's main thread, and on
   a macOS VM a tick took 11 ms or more.
4. `hooks/canvas.ts` makes each frame's PNG by splicing those rows, each in an IDAT chunk of its own with its stored
   CRC, between runs of clear pixels: a frame takes about 1 ms.
5. `tools/smoke.py` and `tools/meter.py` measure it, and CI fails below 58 frames a second. The limit left is
   Claude's own: once a second Claude collects garbage (8 to 30 ms when measured in November 2026; the machines weren't
   written down), and no frame is sent during that time. Sending a 1x1 picture instead of hers is late in exactly the same way, so making her picture smaller
   doesn't help.

### Files

- `hooks/register.tsx`: finds her spots, walks her, and runs the `/dance` settings menu (each menu row is a
  `userConfig` entry in `.claude-plugin/plugin.json`).
- `hooks/dancer.tsx`: draws her with block characters. `hooks/pulse.tsx`: Claude's frames, as above.
  `hooks/pace.ts`: how far apart frames go to Claude while she walks, and how long each takes to make (the
  Smoothness line and the log's `pace` lines).
- `hooks/canvas.ts`: makes a PNG for each frame (60 frames a second, dancing in place and walking) from picture rows
  compressed and checksummed ahead of time. `hooks/walk.ts`: her steps speed up and then slow down, never more than
  one pixel a frame.
- `assets/png`: the 418 source frames (the music video draws 12 pictures a second).
- `assets/rows/1x` (168 x 192) and `assets/rows/2x` (336 x 384, used from height 9): the 2090 frames' rows in packs
  of ten, and her stand at each height.
- `assets/sprites`: the sextant block-character drawings at each height, built with `tools/blocks.py`
  (`python -I tools/blocks.py build . sextant <height>`).

<details>
<summary><b>How the 2090 frames were made, and how to make them again</b></summary>

Each source frame was sharpened to twice the pixels (Real-CUGAN), and frames were drawn between each two, 2090 in all,
so she dances at 60. Drawing k would sit at frame 5k; `assets/times.json` moves each by up to two frames, so a fast
pair gets more in-betweens and a slow one fewer (3 to 8 frames a pair), and within a pair her steps ease toward
the next pair's speed. RIFE draws the in-betweens, except on the six turns (pairs 107 to 109, 124, 196, 290), where
it dissolves one pose into the next: there ToonCrafter draws them.

Every in-between is kept: where RIFE faded one drawing into the next (a blink), `tools/deghost.py` puts that part back
from the nearer drawing, so it changes once, mid-pair; `tools/crisp.py` makes each in-between as crisp as the
drawings; `tools/smoothness.py` (`--times assets/times.json`) fails the build if a frame holds still, a fade is back,
a pair's steps are uneven or the in-betweens go soft.

`bash tools/pictures.sh <realcugan dir> <rife dir> <work dir> assets/rows` builds the rows from `assets/png` with
RIFE alone, drawing k at frame 5k (0.11's frames). It needs the Ubuntu builds of realcugan-ncnn-vulkan 20220728 and
rife-ncnn-vulkan 20221029, a Vulkan GPU, and `python3` with `numpy`, `pillow` and `opencv-python-headless`. 0.12's
frames were made with the scripts in
[`.claude/tooncrafter/` in commit 8b635d4](https://github.com/loilon504/kami-dance/tree/8b635d4/.claude/tooncrafter)
(its `notes.md` says how), which need a CUDA GPU with 24 GB.

</details>

### Measuring smoothness

`python3 -I tools/smoke.py --size 7` opens a Claude session with a ready-made reply in a fake terminal
(`tools/ptyrun.py`, which records every byte), then `tools/meter.py` counts pictures per second and the gaps between
them while she walks. It passes at 58 frames a second or more with the slowest 1% of frames under 25 ms apart: a
looser bar than what the menu calls smooth (16 ms), so CI fails only when frames come clearly late.

Measured with kami-dance 0.13.0 and Claude Code 2.1.345 on a Linux laptop (Intel i7-1355U), at height 12: while she
walks, 63.9 frames a second reached the terminal, the slowest 1% of them 16.8 ms apart, using 0.29 of a CPU core. The
gaps there follow Claude's own redraws (15.7 ms apart in the middle). The menu's Smoothness measures one step earlier,
the frames the mod hands to Claude.

- `--fresh-home` uses a new home folder (as on CI; needs `ANTHROPIC_API_KEY` set to any value).
- `--terminal herdr` tries herdr with only the `env` in settings; `--terminal herdr-bare` tries herdr with nothing set
  up (she must fall back to block characters).
- CI (`.github/workflows/ci.yml`) runs these on Ubuntu.
- Testing on a real Mac (Ghostty, kitty, iTerm2): [docs/mac-checklist.md](docs/mac-checklist.md), in Vietnamese.
- Tests: `claude plugin test .` and `claude plugin validate .`

To run a checkout (here `~/kami-dance`) instead of the installed copy, which is turned off for that session:

```sh
claude --plugin-dir ~/kami-dance --settings '{"enabledPlugins":{"kami-dance@kami-dance":false}}'
```

### The demo pictures

`docs/demo.webp` is a real Ghostty window on GNOME Wayland, filmed through Mutter's own screen cast at 60 frames a
second and kept as an animated WebP, because a GIF plays 50 frames a second at most.
[`.claude/readme/make_demo.sh` in commit ded73e6](https://github.com/loilon504/kami-dance/tree/ded73e6/.claude/readme)
films it again (its `notes.md` says how). The 7-second loop of it in `docs/demo.webp`, `docs/demo-still.webp` (shown
when the reader's system asks for reduced motion), `docs/demo-phone.webp` (shown on screens 600 px wide or less),
`docs/picture-phone.webp`, `docs/blocks.webp` and their stills come from
[`.claude/readme-critique/make_media.sh` in commit 75bf0e8](https://github.com/loilon504/kami-dance/tree/75bf0e8/.claude/readme-critique).

## License

No license has been chosen for kami-dance's code yet. Her drawings come from the music video below, and their rights
stay with its&nbsp;creators.

## Credits

kami-dance is a fan work, unofficial and non-commercial. The dancer comes from the music video for
[「粛聖!! ロリ神レクイエム☆」](https://www.youtube.com/watch?v=Ci_zad39Uhw) (Shukusei!! Loli Kami Requiem☆), an
original song by Shigure Ui, credited as しぐれうい（9さい）, on her first album 『まだ雨はやまない』 (2022). From the
video's own credits:

- Vocals and illustration: Shigure Ui ([@ui_shig on YouTube](https://www.youtube.com/@ui_shig))
- Words: Maron (まろん, IOSYS; [@maron47 on X](https://twitter.com/maron47))
- Music, arrangement and mix: D.watt (IOSYS; [@wattchan on X](https://twitter.com/wattchan))
- Illustration and animation: Gagame (ががめ; [@utsugame on X](https://twitter.com/utsugame))
- Movie: Warabe Hōzuki (鬼灯わらべ)
- Narration: Tamaki Inuyama (犬山たまき)

kami-dance is not affiliated with them, or with Anthropic. Thank you to everyone who made&nbsp;her.
