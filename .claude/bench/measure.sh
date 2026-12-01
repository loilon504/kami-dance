#!/usr/bin/env bash
# Record one copy of the mod with tools/smoke.py (kitty pty, fresh home, 30 s) and print walking and in-place rates.
# usage: measure.sh <name> <size> <mod dir>   (writes .claude/work/runs/<name>-kitty-<size>)
set -uo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
name="$1" size="$2" mod="$3"
run="$here/work/runs/$name-kitty-$size"
rm -rf "$run"
ANTHROPIC_API_KEY=sk-ant-not-a-real-key-0000000000 timeout 150 python3 -I "$mod/tools/smoke.py" --size "$size" \
  --seconds 30 --fresh-home --out "$run" >/dev/null 2>&1
echo "$name size $size:"
python3 -c "import json; d=json.load(open('$run/result.json')); w=d.get('walking',{}); print('  walking fps', w.get('fps'), 'gap', w.get('gap_ms'), '| bytes/s', d['bytes_per_s'], '| cpu cores', d.get('cpu_cores'), '| pass', d['pass'])"
python3 -I "$here/bench/still.py" "$run" --png "$run/still.png" |
  python3 -c "import json,sys; d=json.load(sys.stdin); print('  in place fps', d['fps'], 'over', d['seconds'], 's, gap', d.get('gap_ms'))"
echo "  rows errors: $(grep -c "rows:" "$run/kami.log" || true)"
