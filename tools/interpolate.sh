#!/usr/bin/env bash
# Four drawings between each two of a looping dance, with RIFE v4.6 through two-ground matting (matte.py).
# usage: interpolate.sh <rife-ncnn-vulkan dir> <in dir of f0000.png...> <out dir>
# RIFE's directory mode puts output j at input time j * M / N; with the first drawing copied to the end (M = n + 1)
# and N = 5 * M, output j is at j / 5: every input exactly, four between each pair, the last pair back to the first.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
rife="$1" src="$2" out="$3"
tmp="$out.tmp"
rm -rf "$tmp" && mkdir -p "$tmp/in"
n=$(ls "$src"/f*.png | wc -l)
i=0
for path in $(ls "$src"/f*.png | sort); do
  cp "$path" "$tmp/in/$(printf %05d $i).png"
  i=$((i + 1))
done
cp "$src/f0000.png" "$tmp/in/$(printf %05d $n).png"
python3 -I "$here/matte.py" split "$tmp/in" "$tmp/b" "$tmp/w"
for ground in b w; do
  mkdir -p "$tmp/$ground-mid"
  "$rife/rife-ncnn-vulkan" -m "$rife/rife-v4.6" -i "$tmp/$ground" -o "$tmp/$ground-mid" -n $((5 * (n + 1))) -j 2:2:2
done 2>"$tmp/log"
# Keep outputs j = 0 .. 5n - 1, named f0000.png on.
for ground in b w; do
  mkdir -p "$tmp/$ground-keep"
  for ((j = 0; j < 5 * n; j++)); do
    mv "$tmp/$ground-mid/$(printf %08d $((j + 1))).png" "$tmp/$ground-keep/f$(printf %04d $j).png"
  done
done
python3 -I "$here/matte.py" join "$tmp/b-keep" "$tmp/w-keep" "$out"
rm -rf "$tmp"
