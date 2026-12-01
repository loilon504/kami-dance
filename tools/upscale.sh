#!/usr/bin/env bash
# Upscale clear-ground PNGs 2x with Real-CUGAN (se model, no denoising) through two-ground matting (matte.py).
# usage: upscale.sh <realcugan-ncnn-vulkan dir> <in dir> <out dir>
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
cugan="$1" src="$2" out="$3"
tmp="$out.tmp"
rm -rf "$tmp" && mkdir -p "$tmp"
python3 -I "$here/matte.py" split "$src" "$tmp/b" "$tmp/w"
for ground in b w; do
  mkdir -p "$tmp/$ground-up"
  "$cugan/realcugan-ncnn-vulkan" -i "$tmp/$ground" -o "$tmp/$ground-up" -s 2 -n 0 -m "$cugan/models-se"
done 2>"$tmp/log"
python3 -I "$here/matte.py" join "$tmp/b-up" "$tmp/w-up" "$out"
rm -rf "$tmp"
