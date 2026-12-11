# kami-dance

The dancing girl from "Shukusei!! Loli Kami Requiem" lives in Claude Code's chat. She stands in the empty space to
the right of messages, and on the green and red rows of a diff when Claude edits a file. She has a small stand, walks
back and forth, and scrolls along with the text.

As a real picture she dances at 60 frames a second, as often as Claude redraws the screen: the music video has 12
drawings a second, and the frames between them were drawn in ahead of time. Drawn with block characters she dances
at the music video's 12.

<p align="center">
  <img src="docs/demo.webp" alt="kami-dance in a Claude Code session: the girl dances at 60 frames a second and walks beside Claude's reply, and scrolls with the text" width="900">
</p>

<p align="center"><sub>Filmed in Ghostty 1.4.0 on Linux (Wayland), kami-dance 0.12.0, Claude Code 2.1.337, height 12,
dark theme: 60 frames a second, as Ghostty showed them.</sub></p>

- Ghostty and kitty: she is a real picture.
- herdr: she is a real picture after one setting (see the box below).
- Other terminals (Windows Terminal, ...): she is drawn with block characters.
- A background session (`claude --bg`, watched with `claude attach`): she is drawn with block characters in every
  terminal, because attaching to a background session (Claude Code 2.1.334) can join a picture halfway, and the
  picture's data would then show up in the chat as a line of random letters.

> [!IMPORTANT]
> **Using herdr?** Claude Code doesn't know yet that herdr can draw pictures, so it won't draw them there unless
> you turn them on. Turn them on once, for every session, in `~/.claude/settings.json`:
>
> ```json
> { "env": { "CLAUDE_CODE_FORCE_TERMINAL_IMAGES": "1" } }
> ```
>
> (If the file already has an `"env"` section, add the line `"CLAUDE_CODE_FORCE_TERMINAL_IMAGES": "1"` to it.) Then
> restart Claude. Until you do, she still dances, drawn with block characters, and the mod writes the exact line to
> add in the chat. Reported to Claude Code as
> [anthropics/claude-code#112311](https://github.com/anthropics/claude-code/issues/112311).
>
> For agents: under herdr (`TERM_PROGRAM=herdr`), real pictures need `env.CLAUDE_CODE_FORCE_TERMINAL_IMAGES = "1"`
> in `~/.claude/settings.json`; an alias or a mod setting the variable at runtime does not work.

## Requirements

- The latest Claude Code CLI.
- Claude Code's fullscreen mode (step 2 below turns it on).
- About 830 MB of disk. Her 2090 pictures, at two sizes, take 270 MB, and Claude keeps two copies: the marketplace's
  (550 MB with its git data) and the installed one (284 MB). Installing downloads about 270 MB.

## Install on Linux (Ghostty + herdr)

**1. Install the mod.** Paste into a terminal:

```sh
claude update
claude plugin install kami-dance --marketplace loilon504/kami-dance --scope user --config size=12
```

If asked `Add marketplace?`, type `y`.

**2. Turn on fullscreen.** Start `claude` and type (once is enough):

```
/tui fullscreen
```

**3. Turn on real pictures in herdr.** herdr can draw pictures, but Claude doesn't know it yet, so they have to be
turned on once. Paste into a terminal (this adds `CLAUDE_CODE_FORCE_TERMINAL_IMAGES` to the `env` section of
`~/.claude/settings.json` and leaves the rest as it is):

```sh
python3 -c 'import json,os;p=os.path.expanduser("~/.claude/settings.json");s=json.load(open(p,encoding="utf8")) if os.path.exists(p) else {};s.setdefault("env",{})["CLAUDE_CODE_FORCE_TERMINAL_IMAGES"]="1";json.dump(s,open(p,"w",encoding="utf8"),indent=2,ensure_ascii=False)'
```

Then restart Claude and run `claude` as usual, inside herdr or straight in Ghostty. If you have a `claude-kami` alias
from an older version, you can delete it.

Moving pictures need a graphics card. Ghostty without one (for example under WSL) uses a lot of CPU: in that case
type `/dance` and set "Real pictures" to off (`Ảnh thật: tắt`) so she is drawn with block characters, or hide her
with `/dance off`.

## Install on Windows (Claude Code CLI)

**1. Install the mod.** Paste into PowerShell or Windows Terminal:

```powershell
claude update
claude plugin install kami-dance --marketplace loilon504/kami-dance --scope user --config size=12
```

If asked `Add marketplace?`, type `y`.

**2. Turn on fullscreen.** Start `claude` and type (once is enough):

```
/tui fullscreen
```

Windows Terminal draws her with sextant block characters (each text cell split into six dots). If you see boxes or
question marks instead of her, your font lacks those characters: switch to a font that has them, or hide her with
`/dance off`.

## Usage

Type `/dance` to open the settings menu. Tab or the arrow keys move between buttons, Enter picks one, Esc (or `/dance`
again) closes the menu. The menu's labels are in Vietnamese; the table gives each one.

| Row (label in the menu) | Choices |
|---|---|
| Dancer (`Cô bé`) | show, hide |
| Height (`Cao`) | `−` `+`, from 3 to 15 rows |
| Real pictures (`Ảnh thật`) | when the terminal can draw them (kitty, Ghostty, herdr; never in a background session), or off: always sextant block characters, lighter on the machine |
| Where she dances (`Nhảy ở`) | messages and diffs, messages only, diffs only |
| Walking (`Đi lại`) | on, or off: she dances in place |
| Auto theme (`Theme auto`) | light background, dark background (see "Light and dark themes" below) |

Below the menu she is shown at the chosen height.

Quick commands, without opening the menu:

| Type | Effect |
|---|---|
| `/dance on`, `/dance off` | show, hide her |
| `/dance 12` | 12 rows tall (3 to 15) |
| `/dance on 12` | both |

Every setting is saved and used in all later sessions (they are also in `/config`). Each change reloads the mod.

## Where she shows up

- To the right of a message, where the empty space is tall enough: at height 12 she needs 13 empty rows (one more for
  her stand). The smaller she is, the more often she fits.
- In a diff when Claude edits a file, standing on the green or red background of the added and removed lines.
- When a long line of text runs right under her, her stand rests on it.
- When her spot scrolls off the screen, she moves to another spot that is in view.

## Light and dark themes

The background behind her in a diff is made for both the light and the dark theme. Under the `auto` theme the mod
can't tell whether the terminal's background is light or dark, so it assumes light. If your terminal is dark, type
`/dance` and set "Auto theme" to dark background (`Theme auto: nền tối`), or switch Claude's theme to Dark (type
`/config`, the Theme row).

## Update and uninstall

```sh
claude plugin update kami-dance@kami-dance
```

Restart Claude after updating. To uninstall:

```sh
claude plugin uninstall kami-dance@kami-dance
```

## When she doesn't show up

Type `/dance`. Below the settings menu are two lines:

- **Check** (`Kiểm tra`): whether Claude accepts her pictures in this terminal, and if not, what to fix.
- **Smoothness** (`Độ mượt`): after she has walked once, how many frames a second were sent to Claude, how far apart
  the slowest 1% of frames were, and how long a frame took to make.

The slowest 1% of frames being 16 ms apart or less means smooth: every frame Claude draws has a new picture.

If the terminal can draw pictures but she is drawn with block characters, read the line the mod wrote in the chat
(it starts with `kami-dance`): it says what to fix. In herdr that is the `env` line from the box at the top of this
page; in tmux it is `set -g allow-passthrough on` and `set -g focus-events on` in `~/.tmux.conf`. In a background
session (`claude --bg`) block characters are expected: the menu says so.

Start Claude with the mod's log turned on, then read that file:

```sh
# Linux, macOS
KAMI_DANCE_LOG=/tmp/kami-dance.log claude
```

```powershell
# Windows PowerShell
$env:KAMI_DANCE_LOG = "$env:TEMP\kami-dance.log"; claude
```

The log records the height loaded, whether each message and diff has a spot for her, where she is standing, each
walk (`walk ...`), and how smooth it was (`pace ...`).

## For mod developers

- `hooks/register.tsx`: finds her spots, walks her, and runs the `/dance` settings menu (each menu row is a
  `userConfig` entry in `.claude-plugin/plugin.json`).
- `hooks/dancer.tsx`: draws her with block characters. `hooks/pulse.tsx`: draws nothing; it only tells the mod about
  each of Claude's frames, so the mod sends the next picture in step with them (the mod's own clock runs slowly on
  macOS: each tick goes through Claude's main thread).
- `hooks/canvas.ts`: makes a PNG for each frame (60 frames a second, dancing in place and walking) from picture rows
  compressed and checksummed ahead of time, so nothing is compressed, and no byte of her picture is read, while
  running: Claude runs a mod's code with no JIT. `hooks/walk.ts`: her steps speed up and then slow down, never more
  than one pixel a frame.
- `assets/png`: the 418 source frames (the music video draws 12 pictures a second). Each was sharpened to twice the
  pixels (Real-CUGAN) and frames were drawn between each two, 2090 in all, so she dances at 60. A drawing stands up to
  two frames off every fifth (`assets/times.json`: drawing k's frame), so a fast pair gets more in-betweens and a slow
  one fewer (3 to 8 frames a pair), and within a pair her steps ease toward the next pair's speed. RIFE draws the
  in-betweens, except on the six turns (pairs 107 to 109, 124, 196, 290), where it dissolves one pose into the next:
  there ToonCrafter draws them. Every in-between is kept: where RIFE faded one drawing into the next (a blink),
  `tools/deghost.py` puts that part back from the nearer drawing, so it changes once, mid-pair; `tools/crisp.py`
  makes each in-between as crisp as the drawings; `tools/smoothness.py` (`--times assets/times.json`) fails the
  build if a frame holds still, a fade is back, a pair's steps are uneven or the in-betweens go soft.
  `assets/rows/1x` (168 x 192) and `assets/rows/2x` (336 x 384, used from height 9): those frames' rows in packs of
  ten, and her stand at each height. `bash tools/pictures.sh <realcugan dir> <rife dir> <work dir> assets/rows`
  builds them from `assets/png` with RIFE alone, drawing k at frame 5k (0.11's frames). 0.12's were made with the
  scripts in commit 8b635d4 (`.claude/tooncrafter/`, its `notes.md` says how), which need a CUDA GPU with 24 GB.
  `pictures.sh` needs the Ubuntu builds of realcugan-ncnn-vulkan 20220728 and rife-ncnn-vulkan 20221029, a Vulkan
  GPU, and `python3` with `numpy`, `pillow` and `opencv-python-headless`.
  `assets/sprites`: the sextant block-character drawings at each height, built with `tools/blocks.py`
  (`python -I tools/blocks.py build . sextant <height>`).
- Measuring smoothness: `python3 -I tools/smoke.py --size 7` opens a Claude session with a ready-made reply in a fake
  terminal (`tools/ptyrun.py`, which records every byte), then `tools/meter.py` counts pictures per second and the
  gaps between them while she walks. It passes at 58 frames a second or more with the slowest 1% of frames under
  25 ms apart. `--fresh-home` uses a new home folder (as on CI; needs `ANTHROPIC_API_KEY` set to any value),
  `--terminal herdr` tries herdr with only the `env` in settings, `--terminal herdr-bare` tries herdr with nothing set
  up (she must fall back to block characters). CI (`.github/workflows/ci.yml`) runs these on Ubuntu.
- The limit left is Claude's own: once a second Claude collects garbage (8 to 30 ms on the test machines), and no
  frame is sent during that time. Sending a 1x1 picture instead of hers is late in exactly the same way, so making
  her picture smaller doesn't help.
- Testing on a real Mac (Ghostty, kitty, iTerm2): [docs/mac-checklist.md](docs/mac-checklist.md).
- `docs/demo.webp`: a real Ghostty window on GNOME Wayland, filmed through Mutter's own screen cast at 60 frames a
  second and kept as an animated WebP, because a GIF plays 50 frames a second at most.
  `bash .claude/readme/make_demo.sh` in commit ded73e6 films it again (its `notes.md` says how).
- Trying it out: `claude plugin test .` and `claude plugin validate .`
