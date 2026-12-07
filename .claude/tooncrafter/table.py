"""Print judge_pairs.py output as a table: hitch, largest step over RIFE's, crispness (min, mean), fade excess.

usage: python -I table.py <judge json>...
"""
import json
import sys

for path in sys.argv[1:]:
    rows = json.load(open(path))
    rife = {r["pair"]: r for r in rows if r["run"] == "rife"}
    print("pair run        hitch  maxstep/rife  crisp min  mean   excess max")
    for r in rows:
        k = r["pair"]
        print(f"{k:4d} {r['run']:10s} {r['hitch'] or 0:5.2f}  {max(r['steps']) / max(rife[k]['steps']):5.2f}"
              f"         {min(r['crisp']):.3f}  {sum(r['crisp']) / 4:.3f}  {max(r['excess']):+.3f}")
