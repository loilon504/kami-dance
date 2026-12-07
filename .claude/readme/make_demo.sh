#!/usr/bin/env bash
# Film the README demo and make docs/demo.webp: Ghostty's own defaults (dark), 108 x 34 cells, height 12, the
# greet.py session; she dances, walks, the chat scrolls up six wheel steps at 11 s and back down at 15 s.
# Needs GNOME on Wayland (Mutter's screen cast), Ghostty, gst-launch-1.0 with pipewiresrc and gst-libav, ffmpeg,
# python3 with pillow (webp). A Ghostty window opens for ~25 s: leave it in view (a hidden window is not drawn).
# usage: bash .claude/readme/make_demo.sh [work dir]   (from the repo root)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
work="${1:-.claude/work/readme/final}"
keys=()
for t in 11.0 11.1 11.2 11.3 11.4 11.5; do keys+=(--key "$t:\\x1b[<64;50;12M"); done
for t in 15.0 15.1 15.2 15.3 15.4 15.5; do keys+=(--key "$t:\\x1b[<65;50;12M"); done
python3 -I "$here/film.py" . 12 "$work" 24 "${keys[@]}"
python3 -I tools/meter.py "$work/demo.bin" --from 2.5 --to 17.5
python3 -I "$here/encode.py" "$work/film.mkv" 3.5 15 docs/demo.webp --quality 95 --kmin 30 --kmax 60
