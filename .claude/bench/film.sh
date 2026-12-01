#!/usr/bin/env bash
# Film one copy of the mod in a real Ghostty window: open it on X11 (XWayland, so ffmpeg can grab it), let the
# session settle, record the window losslessly at 60 frames a second, save one still, close it.
# usage: film.sh <mod dir> <size> <out dir> [settle seconds] [record seconds] [walk on|off]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
mod="$1" size="$2" out="$3" settle="${4:-12}" seconds="${5:-8}" walk="${6:-on}"
mkdir -p "$out"
class="kami.bench.run$$"
rm -f "$out/kami.log"
KAMI_LOG_OUT="$(cd "$out" && pwd)/kami.log" ANTHROPIC_API_KEY=sk-ant-not-a-real-key-0000000000 GDK_BACKEND=x11 DISPLAY="${DISPLAY:-:0}" \
  ghostty --gtk-single-instance=false --class="$class" --window-width=120 --window-height=40 \
  -e python3 -I "$here/ghostty_run.py" "$mod" "$size" "$walk" >"$out/ghostty.log" 2>&1 &
pid=$!
trap 'kill $pid 2>/dev/null || true' EXIT
id=""
for _ in $(seq 1 50); do
  # The biggest window of the class: GTK also makes a 1x1 leader window that cannot be grabbed.
  id=$(xwininfo -root -tree 2>/dev/null | grep -i "\"$class\"" |
    awk '{ if (match($0, /[0-9]+x[0-9]+\+/)) { split(substr($0, RSTART, RLENGTH - 1), s, "x"); if (s[1] * s[2] > best) { best = s[1] * s[2]; id = $1 } } } END { if (best > 100) print id }' || true)
  [ -n "$id" ] && id=$((id))
  [ -n "$id" ] && break
  sleep 0.2
done
[ -n "$id" ] || { echo "no window for $class" >&2; exit 1; }
echo "window $id" >&2
sleep "$settle"
date +%s.%N >"$out/film.start"
ffmpeg -v warning -y -f x11grab -framerate 60 -window_id "$id" -i "${DISPLAY:-:0}" -t "$seconds" \
  -c:v libx264rgb -crf 0 -preset ultrafast "$out/film.mkv"
ffmpeg -v error -y -sseof -1 -i "$out/film.mkv" -frames:v 1 -update 1 "$out/still.png"
