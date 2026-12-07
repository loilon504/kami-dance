#!/usr/bin/env bash
# Set up the ToonCrafter work on a Linux machine with an NVIDIA GPU (done on 8x A100 80 GB, driver 570, CUDA 12.8).
# Everything lands in .claude/tools/ (git-excluded with .claude/work/ through .git/info/exclude):
#   envs/kami   python 3.12: the repo's tools (numpy, pillow, opencv-python-headless) and the LPIPS judge (CPU torch)
#   envs/toon   python 3.8.5: ToonCrafter (torch 2.0.0 cu118, its requirements.txt less torch/xformers/gradio)
#   ToonCrafter github.com/Doubiiu/ToonCrafter (b0c47ff, 2025-03-19), checkpoints/tooncrafter_512_interp_v1/model.ckpt
#     from huggingface.co/Doubiiu/ToonCrafter (sha256 e4df5aec..., 10502492136 bytes; the HF repo's LICENSE is Apache-2.0)
#   envs/vfi    python 3.11: other interpolators to judge against RIFE 4.6 (torch 2.4.1 cu121, cupy for GMFSS's softsplat)
#   vs-rife github.com/HolyWu/vs-rife (MIT, 3488617, 2026-05-10): RIFE 4.x nets; weights from its 'model' release
#   vs-gmfss_fortuna github.com/HolyWu/vs-gmfss_fortuna (MIT, f4f990a, 2023-04-08): GMFSS Fortuna, anime-trained, LFS weights
# usage: bash .claude/tooncrafter/setup.sh   (from the repo root)
set -euo pipefail
tools="$(pwd)/.claude/tools"
mkdir -p "$tools"
grep -qx '.claude/work/' .git/info/exclude || printf '.claude/work/\n.claude/tools/\n' >> .git/info/exclude

[ -d "$tools/ToonCrafter" ] || git clone -q https://github.com/Doubiiu/ToonCrafter "$tools/ToonCrafter"
ckpt="$tools/ToonCrafter/checkpoints/tooncrafter_512_interp_v1/model.ckpt"
mkdir -p "$(dirname "$ckpt")"
[ -s "$ckpt" ] || curl -sL -C - --retry 5 -o "$ckpt" https://huggingface.co/Doubiiu/ToonCrafter/resolve/main/model.ckpt

if [ ! -x "$tools/envs/kami/bin/python" ]; then
  conda create -y -q -p "$tools/envs/kami" python=3.12
  "$tools/envs/kami/bin/pip" install -q numpy pillow opencv-python-headless lpips
  "$tools/envs/kami/bin/pip" install -q torch torchvision --index-url https://download.pytorch.org/whl/cpu
fi
if [ ! -x "$tools/envs/toon/bin/python" ]; then
  conda create -y -q -p "$tools/envs/toon" python=3.8.5
  "$tools/envs/toon/bin/pip" install -q torch==2.0.0 torchvision==0.15.1 --index-url https://download.pytorch.org/whl/cu118
  "$tools/envs/toon/bin/pip" install -q --no-deps xformers==0.0.19  # its VAE decoder (autoencoder_dualref.py) needs it
  grep -v -E '^(torch|torchvision|xformers|gradio)' "$tools/ToonCrafter/requirements.txt" > "$tools/toon-requirements.txt"
  "$tools/envs/toon/bin/pip" install -q -r "$tools/toon-requirements.txt"
fi
if [ ! -x "$tools/envs/vfi/bin/python" ]; then
  conda create -y -q -p "$tools/envs/vfi" python=3.11
  "$tools/envs/vfi/bin/pip" install -q torch==2.4.1 torchvision==0.19.1 --index-url https://download.pytorch.org/whl/cu121
  "$tools/envs/vfi/bin/pip" install -q numpy pillow opencv-python-headless lpips "cupy-cuda12x==13.3.0"
fi
for r in "vs-rife 3488617283db7c428a83ba4a19382285da698b6a" "vs-gmfss_fortuna f4f990a456678942beb7bcbca3fd5645d139ebe4"; do
  set -- $r
  [ -d "$tools/$1" ] || { GIT_LFS_SKIP_SMUDGE=1 git clone -q "https://github.com/HolyWu/$1" "$tools/$1" && git -C "$tools/$1" checkout -q "$2"; }
done
git -C "$tools/vs-gmfss_fortuna" lfs pull
# softsplat.py compiles its kernels with cupy.cuda.compile_with_cache, which cupy 13 removed: same call via RawModule.
sed -i 's/cupy.cuda.compile_with_cache(\(objCudacache\[strKey\]\[.strKernel.\]\), \(tuple(.*)\))\.get_function/cupy.RawModule(code=\1, options=\2).get_function/' \
  "$tools/vs-gmfss_fortuna/vsgmfss_fortuna/softsplat.py"
mkdir -p "$tools/vs-rife/vsrife/models"
for v in 4.6 4.17 4.22 4.25 4.25.heavy 4.26 4.26.heavy; do
  f="$tools/vs-rife/vsrife/models/flownet_v$v.pkl"
  [ -s "$f" ] || curl -sL --retry 5 -o "$f" "https://github.com/HolyWu/vs-rife/releases/download/model/flownet_v$v.pkl"
done
echo ok
