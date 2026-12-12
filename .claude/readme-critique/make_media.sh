#!/usr/bin/env bash
# Make the README's hero loop and its extra pictures: docs/demo-still.webp (shown when the reader's system asks for reduced
# motion) and docs/demo-phone.webp (shown on screens 600 px wide or less), both from the film behind docs/demo.webp,
# and docs/blocks.webp, from a new film with Real pictures off (sextant block characters).
# Needs what make_demo.sh needs (commit ded73e6, .claude/readme/): GNOME on Wayland, Ghostty, gst-launch-1.0 with
# pipewiresrc and gst-libav, ffmpeg, python3 with pillow. A Ghostty window opens for ~15 s: leave it in view.
# usage: bash .claude/readme-critique/make_media.sh [demo film] [blocks work dir]   (from the repo root)
#   demo film: the film.mkv make_demo.sh left in its work dir (default .claude/work/readme/final/film.mkv)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
demo="${1:-.claude/work/readme/final/film.mkv}"
blocks="${2:-.claude/work/readme-critique/blocks}"
# Her corner of the 1080 x 648 film: from the column where the reply's longest line breaks between words to just
# left of the status glyph, from below the diff to above the input box.
crop=430:336:450:236
KAMI_FILM_OPTIONS='{"pictures": "off"}' python3 -I "$here/film.py" . 12 "$blocks" 12
# The hero: 7 s of make_demo.sh's film (it cut 3.5-18.5 s, 7.1 MB), her walk and the screen scrolling up and back,
# 3.3 MB; it starts and ends with the screen at the bottom, so the loop barely jumps.
python3 -I "$here/encode.py" "$demo" 9.5 7 docs/demo.webp --quality 95 --kmin 30 --kmax 60
python3 -I "$here/encode.py" "$blocks/film.mkv" 2.0 8.5 docs/blocks.webp --quality 90 --kmin 30 --kmax 60 --crop "$crop"
python3 -I "$here/encode.py" "$demo" 3.5 4 docs/demo-phone.webp --quality 90 --kmin 30 --kmax 60 --crop "$crop"
ffmpeg -v error -y -ss 9.5 -i "$demo" -frames:v 1 -c:v libwebp -quality 90 docs/demo-still.webp
# Stills for readers whose system asks for reduced motion, cut the same way as the clips beside them.
ffmpeg -v error -y -ss 9.5 -i "$demo" -frames:v 1 -vf "crop=$crop" -c:v libwebp -quality 90 docs/demo-phone-still.webp
ffmpeg -v error -y -ss 5.0 -i "$blocks/film.mkv" -frames:v 1 -vf "crop=$crop" -c:v libwebp -quality 90 docs/blocks-still.webp
# The real picture beside the blocks, from a later stretch than the phone's hero (3.5-7.5 s), before the screen
# scrolls at 12.2 s: on a phone both play within one screen.
python3 -I "$here/encode.py" "$demo" 8.0 3.9 docs/picture-phone.webp --quality 90 --kmin 30 --kmax 60 --crop "$crop"
ffmpeg -v error -y -ss 10.0 -i "$demo" -frames:v 1 -vf "crop=$crop" -c:v libwebp -quality 90 docs/picture-phone-still.webp
