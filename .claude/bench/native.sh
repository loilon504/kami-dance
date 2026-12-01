#!/usr/bin/env bash
# Run one copy of the mod in a real Ghostty window on Wayland (the GPU path), through relay.py, which records when
# Ghostty took each byte. The record reads like a smoke run: still.py and tools/meter.py measure it.
# usage: native.sh <mod dir> <size> <out dir> [seconds] [walk on|off]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
mod="$(cd "$1" && pwd)" size="$2" out="$3" seconds="${4:-30}" walk="${5:-on}"
mkdir -p "$out"
out="$(cd "$out" && pwd)"
rm -f "$out/kami.log" "$out/smoke.bin" "$out/smoke.bin.meta.json"
KAMI_LOG_OUT="$out/kami.log" ANTHROPIC_API_KEY=sk-ant-not-a-real-key-0000000000 \
  ghostty --gtk-single-instance=false --class="kami.bench.native$$" --window-width=120 --window-height=40 \
  -e python3 -I "$here/relay.py" "$out/smoke.bin" "$seconds" -- python3 -I "$here/ghostty_run.py" "$mod" "$size" "$walk" \
  >"$out/ghostty.log" 2>&1 &
pid=$!
for _ in $(seq 1 $(( (seconds + 20) * 5 ))); do
  [ -f "$out/smoke.bin.meta.json" ] && break
  sleep 0.2
done
kill $pid 2>/dev/null || true
[ -f "$out/smoke.bin.meta.json" ] || { echo "no record" >&2; exit 1; }
