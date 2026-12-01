#!/usr/bin/env bash
# How fast ffmpeg can grab a Ghostty window under XWayland: films tick60.py (a 60 Hz bar) whole and in a strip.
# usage: grabtest.sh <out dir> [env assignments for ghostty...]
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="$1"; shift
mkdir -p "$out"
class="kami.bench.grab$$"
env "$@" GDK_BACKEND=x11 ghostty --gtk-single-instance=false --class="$class" --window-width=120 --window-height=40 \
  -e python3 -I "$here/tick60.py" >"$out/ghostty.log" 2>&1 &
pid=$!
id=""
for _ in $(seq 1 50); do
  id=$(xwininfo -root -tree 2>/dev/null | grep -i "\"$class\"" |
    awk '{ if (match($0, /[0-9]+x[0-9]+\+/)) { split(substr($0, RSTART, RLENGTH - 1), s, "x"); if (s[1] * s[2] > best) { best = s[1] * s[2]; id = $1 } } } END { if (best > 100) print id }')
  [ -n "$id" ] && break
  sleep 0.2
done
sleep 2
ffmpeg -v error -y -f x11grab -framerate 60 -window_id $((id)) -i :0 -t 4 -c:v libx264rgb -crf 0 -preset ultrafast "$out/whole.mkv"
ffmpeg -v error -y -f x11grab -framerate 60 -window_id $((id)) -grab_x 0 -grab_y 220 -video_size 1300x40 -i :0 -t 4 \
  -c:v libx264rgb -crf 0 -preset ultrafast "$out/strip.mkv"
kill $pid
for f in whole strip; do
  mkdir -p "$out/$f" && mv "$out/$f.mkv" "$out/$f/film.mkv"
  echo "$f: $("$here/../tools/venv/bin/python" -I "$here/film_rate.py" "$out/$f")"
done
