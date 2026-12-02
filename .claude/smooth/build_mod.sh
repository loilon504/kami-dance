#!/usr/bin/env bash
# A copy of the mod whose pictures come from <frames 2x dir> (f0000.png .. f2089.png at 336 x 384): halved for 1x
# (tools/shrink.py), packed (tools/rows.py). The repo's own assets/rows stay as they are.
# usage: build_mod.sh <frames 2x dir> <mod out dir>
set -euo pipefail
repo="$(cd "$(dirname "$0")/../.." && pwd)"
src="$(cd "$1" && pwd)" out="$2"
py="$repo/.claude/tools/venv/bin/python"
rm -rf "$out" && mkdir -p "$out/assets"
cp -r "$repo/.claude-plugin" "$repo/hooks" "$repo/tools" "$out/"
cp -r "$repo/assets/png" "$repo/assets/sprites" "$out/assets/"
"$py" -I "$repo/tools/shrink.py" "$src" "$out/work-1x"
"$py" -I "$repo/tools/rows.py" "$out/work-1x" "$out/assets/rows/1x"
"$py" -I "$repo/tools/rows.py" "$src" "$out/assets/rows/2x"
rm -rf "$out/work-1x"
