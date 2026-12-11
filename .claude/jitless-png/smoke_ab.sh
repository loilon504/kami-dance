#!/usr/bin/env bash
# tools/smoke.py on main and on this branch, taking turns, at heights 7, 12 and 15, with one Claude binary;
# prints each run's result and the mod's own pace lines (make p50/p99: a frame made, base64 included).
# usage: bash .claude/jitless-png/smoke_ab.sh <main worktree> <out dir> <claude binary> [seconds 30]
set -uo pipefail
main=$1 out=$2 claude=$3 seconds=${4:-30}
here=$(git rev-parse --show-toplevel)
# Only a session is shown: nothing is asked of the model, any key does (as on CI).
export ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY:-sk-ant-ci-not-a-real-key-0000000000}
for size in 7 12 15; do
  for side in main next; do
    dir=$here
    [ "$side" = main ] && dir=$main
    run="$out/$side-$size"
    python3 -I "$dir/tools/smoke.py" --fresh-home --size "$size" --seconds "$seconds" --out "$run" --claude "$claude" >"$run.out" 2>&1
    echo "== $side height $size: exit $?"
    python3 -I -c 'import json,sys; r=json.load(open(sys.argv[1])); w=r.get("walking",{}); print("pass" if r["pass"] else "FAIL", "fps", w.get("fps"), "gap", w.get("gap_ms"), "cores", r.get("cpu_cores"), "bytes/s", r.get("bytes_per_s"))' "$run/result.json"
    grep -a '^.*pace' "$run/kami.log" | sed 's/^.*pace/  pace/'
    rm -f "$run/smoke.bin"
  done
done
