#!/usr/bin/env bash
# Render the README through GitHub's Markdown API and wrap it like a repo page column.
set -euo pipefail
repo=/home/bioturing/workspace/personal/kami-dance
out="$(dirname "$0")"
python3 -I -c 'import json,sys; print(json.dumps({"text": open(sys.argv[1], encoding="utf8").read(), "mode": "markdown", "context": "loilon504/kami-dance"}))' "$repo/README.md" > "$out/req.json"
gh api -X POST markdown --input "$out/req.json" > "$out/body.html"
# github.com leaves an <img> inside <picture> unwrapped; the Markdown API wraps it in a link, which would
# make the browser ignore the <source> elements. Unwrap it as github.com does.
python3 -I -c 'import re,sys; p=sys.argv[1]; s=open(p).read(); s=re.sub(r"(<picture>(?:(?!</picture>).)*?)<a [^>]*>(<img [^>]*>)</a>", r"\1\2", s, flags=re.S); open(p,"w").write(s)' "$out/body.html"
rm -rf "$out/docs"; ln -s "$repo/docs" "$out/docs"
{
  printf '<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>README preview</title><link rel="stylesheet" href="gh.css">'
  printf '<style>body{margin:0;background:#fff}.wrap{max-width:830px;margin:0 auto;padding:32px}@media (max-width:600px){.wrap{padding:16px}}</style></head><body><div class="wrap"><article class="markdown-body">'
  cat "$out/body.html"
  printf '</article></div></body></html>'
} > "$out/index.html"
