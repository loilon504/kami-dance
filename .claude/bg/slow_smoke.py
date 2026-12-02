"""tools/smoke.py with a slow terminal: the pty is read at most RATE bytes a second, as a busy multiplexer (herdr
with the machine loaded) reads it. Claude's writes then wait on the terminal: does a picture escape stay whole?
usage: SLOW_RATE=2e6 [SLOW_TYPE=12:38:0.05] python3 -I slow_smoke.py <smoke.py args...>   (then: apc_scan.py <out>/smoke.bin)
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import smoke  # noqa: E402

RATE = float(os.environ.get("SLOW_RATE", "2e6"))
real_read = os.read
state = {"t0": None, "n": 0}


def slow_read(fd: int, n: int) -> bytes:
    if state["t0"] is None:
        state["t0"] = time.monotonic()
    data = real_read(fd, min(n, 8192))
    state["n"] += len(data)
    ahead = state["n"] / RATE - (time.monotonic() - state["t0"])
    if ahead > 0:
        time.sleep(ahead)
    return data


TYPE = os.environ.get("SLOW_TYPE")  # "t0:t1:every": type a key every `every` s from t0 to t1 (Claude redraws)
real_record = smoke.ptyrun.record


def record(out, seconds, cwd, argv, env, keys, size, cpu):
    if TYPE:
        t0, t1, every = map(float, TYPE.split(":"))
        t, i = t0, 0
        while t < t1:
            keys.append((t, b"\x7f" if i % 40 == 39 else b"x"))
            t, i = t + every, i + 1
        keys.sort(key=lambda k: k[0])
    return real_record(out, seconds, cwd, argv, env, keys, size, cpu)


smoke.ptyrun.record = record
os.read = slow_read
sys.argv = ["smoke.py"] + sys.argv[1:]
sys.exit(smoke.main())
