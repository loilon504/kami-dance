#!/usr/bin/env bash
# Held-out drawings: interpolate drawing k-1 to k+1 at t = .5 with RIFE and keep the result next to drawing k, the
# artist's own in-between, for every k (both parities, each a directory run of every other drawing, looping).
# usage: heldout.sh <rife binary> <model dir> <black dir> <white dir> <out dir> [extra rife flags...]
#   black/white dirs: the drawings f0000.png .. on black and on white (matte.py split); writes <out dir>/f{k}.png RGBA
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
bin="$1" model="$2" black="$3" white="$4" out="$5"; shift 5
tmp="$out.tmp"; rm -rf "$tmp"; mkdir -p "$out"
n=$(ls "$black"/f*.png | wc -l)
for p in 0 1; do
  for g in b w; do
    src=$([ $g = b ] && echo "$black" || echo "$white")
    mkdir -p "$tmp/$p/$g-in" "$tmp/$p/$g-out"
    i=0
    for ((k = p; k < n + p + 1; k += 2)); do   # every other drawing, wrapping past the end once
      cp "$src/f$(printf %04d $((k % n))).png" "$tmp/$p/$g-in/$(printf %05d $i).png"; i=$((i + 1))
    done
    "$bin" -m "$model" -i "$tmp/$p/$g-in" -o "$tmp/$p/$g-out" -n $((2 * i)) -j 2:2:2 "$@" 2>>"$tmp/log"
  done
  i=0
  for ((k = p; k < n + p - 1; k += 2)); do
    mid=$(( (k + 1) % n ))
    for g in b w; do
      mkdir -p "$tmp/$g-keep"
      cp "$tmp/$p/$g-out/$(printf %08d $((2 * i + 2))).png" "$tmp/$g-keep/f$(printf %04d $mid).png"
    done
    i=$((i + 1))
  done
done
"$here/../tools/venv/bin/python" -I "$here/../../tools/matte.py" join "$tmp/b-keep" "$tmp/w-keep" "$out"
rm -rf "$tmp"
