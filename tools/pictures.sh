#!/usr/bin/env bash
# Rebuild the picture rows from assets/png: twice the pixels (upscale.sh), four frames between each two
# (interpolate.sh), every one kept with its fades put back from the nearer drawing (deghost.py) and as crisp as the
# drawings (crisp.py), checked to connect (smoothness.py), halved again for 1x (shrink.py), then rows.py.
# usage: pictures.sh <realcugan-ncnn-vulkan dir> <rife-ncnn-vulkan dir> <work dir> <rows dir>
#   writes <rows dir>/1x and <rows dir>/2x (assets/rows to replace the mod's own)
# The two tool dirs are the Ubuntu zips of github.com/nihui/realcugan-ncnn-vulkan 20220728 and
# github.com/nihui/rife-ncnn-vulkan 20221029, unpacked. Needs a Vulkan GPU and python3 with numpy, pillow and
# opencv-python-headless.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
cugan="$1" rife="$2" work="$3" rows="$4"
bash "$here/upscale.sh" "$cugan" "$here/../assets/png" "$work/up2x"
bash "$here/interpolate.sh" "$rife" "$work/up2x" "$work/mid2x"
python3 -I "$here/deghost.py" "$work/mid2x" "$work/clean2x"
python3 -I "$here/crisp.py" "$work/clean2x" "$work/final2x"
python3 -I "$here/smoothness.py" "$work/final2x"
python3 -I "$here/shrink.py" "$work/final2x" "$work/final1x"
for scale in 1x 2x; do
  python3 -I "$here/rows.py" "$work/final$scale" "$rows/$scale"
done
