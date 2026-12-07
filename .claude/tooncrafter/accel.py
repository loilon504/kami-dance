"""How sharply speed changes from one frame to the next over the whole loop, from judge_motion.py's LPIPS steps:
for each two steps in a row where both move (LPIPS > MOVES), the larger over the smaller. Split into steps that meet
at a drawing (boundary: the last step of one pair, the first of the next) and steps inside a pair. Even spacing inside
pairs leaves the speed to jump at every drawing; easing spreads that change over the pair.

usage: python -I accel.py <motion json>...
"""
import json
import sys

import numpy as np

MOVES = 0.02

for path in sys.argv[1:]:
    rows = sorted(json.load(open(path))["pairs"], key=lambda r: r["pair"])
    s = np.array([x for r in rows for x in r["lp"]])
    a, b = s, np.roll(s, -1)
    ok = (a > MOVES) & (b > MOVES)
    r = np.maximum(a, b) / np.minimum(a, b)
    at = (np.arange(len(s)) % 5) == 4
    out = {}
    for name, m in (("boundary", ok & at), ("inside", ok & ~at), ("all", ok)):
        v = r[m]
        out[name] = {"p50": round(float(np.median(v)), 2), "p95": round(float(np.percentile(v, 95)), 2),
                     "max": round(float(v.max()), 2), ">2": int((v > 2).sum()), "n": int(m.sum())}
    print(path.split("/")[-1], json.dumps(out))
