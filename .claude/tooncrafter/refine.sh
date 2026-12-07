#!/usr/bin/env bash
# Iterative SDEdit on the turns: ToonCrafter redraws each turn's chosen 16 frames (post.py's all/, residual fixed),
# noised only a little (--strength), so its temporal attention redraws the details the frames disagree on (the pops)
# while the shapes and the path stay. Frames are redrawn, never blended. Then post.py (residual + arc) and dense.py
# (RIFE between the 16 frames) as for every seed, so turn_seeds.py can pick among them.
#
# usage: bash refine.sh <base map k=run,...> <tag> "<strengths>" "<seeds>" "<gpus>"
#   e.g. bash refine.sh 107=sd0.8-s19,108=sd0.75-s3 rfZ ".3 .45 .6" "1 2 3 4 5 6" "2 3 4 5 6 7"
#   writes .claude/work/init-<tag>/<k>/{00..15}.png, toon/<tag><s>-s<seed>, post/<tag><s>-s<seed>-ra,
#   samples/dense-<tag><s>-s<seed>
set -euo pipefail
cd "$(dirname "$0")/../.."
W=.claude/work
T=.claude/tools
map=$1 tag=$2 strengths=$3 seeds=$4 gpus=($5)
pairs=$(echo "$map" | tr ',' '\n' | cut -d= -f1 | paste -sd,)
init=$W/init-$tag
for kv in $(echo "$map" | tr ',' ' '); do
  k=${kv%%=*} run=${kv#*=}
  mkdir -p "$init/$k"
  for i in $(seq -w 0 15); do ln -f "$W/post/$run-ra/$k/all/$i.png" "$init/$k/$i.png"; done
done
jobs=()
for s in $strengths; do for seed in $seeds; do jobs+=("$s:$seed"); done; done
one() {  # strength:seed gpu
  local s=${1%%:*} seed=${1#*:} g=$2 name=$tag${1%%:*}-s${1#*:}
  CUDA_VISIBLE_DEVICES=$g nice -n 19 $T/envs/toon/bin/python -I .claude/tooncrafter/toon.py $T/ToonCrafter $W/ship2x \
    "$W/toon/$name" --pairs "$pairs" --seed "$seed" --init "$init" --strength "$s" > "$W/toon/log-$name.txt" 2>&1
  nice -n 19 $T/envs/kami/bin/python -I .claude/tooncrafter/post.py $W/ship2x "$W/toon/$name" "$W/post/$name-ra" \
    --pairs "$pairs" >> "$W/toon/log-$name.txt" 2>&1
  CUDA_VISIBLE_DEVICES=$g nice -n 19 $T/envs/vfi/bin/python -I .claude/tooncrafter/dense.py "$W/samples/dense-$name" \
    --pairs "$pairs" "$W/post/$name-ra" >> "$W/toon/log-$name.txt" 2>&1
  echo "$name done"
}
i=0
for j in "${jobs[@]}"; do
  one "$j" "${gpus[$((i % ${#gpus[@]}))]}" &
  i=$((i + 1))
  if (( i % (2 * ${#gpus[@]}) == 0 )); then wait; fi  # two runs a GPU at a time
done
wait
