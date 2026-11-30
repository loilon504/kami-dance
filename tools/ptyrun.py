"""Run a command in a pseudo-terminal, type keys at set times, record every byte it writes with a timestamp.

usage: python3 -I ptyrun.py <out.bin> <seconds> <cwd> [--env K=V ...] [--unset K ...] [--keys "t:text" ...]
                            [--size COLSxROWS] [--cpu T0:T1] -- command args...
The record is a sequence of reads: 8-byte float time (s since start, when the read returned, little-endian), 4-byte
length, the bytes.
<out.bin>.meta.json holds the wall-clock time the record started at (wall_start, s since the epoch), and with
--cpu the CPU seconds the command and every process under it used between T0 and T1 (s into the record).
A key's text takes backslash escapes (\\r, \\x1b[B). The terminal is COLSxROWS cells of 10x20 pixels (120x40).
"""
import json
import os
import pty
import select
import signal
import struct
import subprocess
import sys
import threading
import time

if sys.platform != "win32":
    import fcntl
    import termios


def tree_cpu(root: int) -> float:
    """CPU seconds (user + system) of root and every process under it."""
    procs: dict[int, tuple[int, float]] = {}
    if os.path.isdir("/proc"):
        tick = os.sysconf("SC_CLK_TCK")
        for d in os.listdir("/proc"):
            if not d.isdigit():
                continue
            try:
                raw = open(f"/proc/{d}/stat").read()
            except OSError:
                continue
            f = raw[raw.rfind(")") + 2 :].split()
            procs[int(d)] = (int(f[1]), (int(f[11]) + int(f[12])) / tick)
    else:
        out = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,time="], capture_output=True, text=True).stdout
        for line in out.splitlines():
            pid, ppid, t = line.split()
            secs = 0.0
            for part in t.replace("-", ":").split(":"):
                secs = secs * 60 + float(part)
            procs[int(pid)] = (int(ppid), secs)
    total, todo = 0.0, [root]
    while todo:
        p = todo.pop()
        total += procs.get(p, (0, 0.0))[1]
        todo += [c for c, (pp, _) in procs.items() if pp == p]
    return total


def stop(pid: int, wait: float = 5.0) -> None:
    """Kills the command and everything it started (pty.fork made it a session and group leader), and reaps it,
    waiting `wait` seconds at most."""
    for kill in (lambda: os.killpg(pid, signal.SIGKILL), lambda: os.kill(pid, signal.SIGKILL)):
        try:
            kill()
        except (ProcessLookupError, PermissionError):
            pass
    end = time.monotonic() + wait
    while time.monotonic() < end:
        try:
            if os.waitpid(pid, os.WNOHANG)[0] != 0:
                return
        except ChildProcessError:
            return
        time.sleep(0.05)


def record(out: str, seconds: float, cwd: str, argv: list[str], env: dict[str, str],
           keys: list[tuple[float, bytes]], size: tuple[int, int] = (120, 40), cpu_at: list[float] | None = None) -> dict:
    """Runs argv in a pty for `seconds`, typing `keys`; writes the record and its meta; returns the meta."""
    cpu_at = list(cpu_at or [])
    keys = sorted(keys)
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(cwd)
        os.execvpe(argv[0], argv, env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", size[1], size[0], size[0] * 10, size[1] * 20))
    os.set_blocking(fd, False)
    meta: dict = {"wall_start": time.time(), "size": list(size), "argv": argv}
    start = time.monotonic()
    samples: list[tuple[float, float]] = []
    samplers: list[threading.Thread] = []
    # Each read, stamped when it returns, kept in memory: a pty on macOS hands 1 KB a read, so the writer waits on
    # every one; nothing here may stall between reads (the CPU samples run beside, the record is written after).
    reads: list[tuple[float, bytes]] = []
    done = False
    while not done:
        now = time.monotonic() - start
        if now > seconds:
            break
        if cpu_at and now >= cpu_at[0]:
            cpu_at.pop(0)
            sampler = threading.Thread(target=lambda at=now: samples.append((at, tree_cpu(pid))), daemon=True)
            sampler.start()
            samplers.append(sampler)
        while keys and keys[0][0] <= now:
            os.write(fd, keys.pop(0)[1])
        r, _, _ = select.select([fd], [], [], 0.005)
        if fd not in r:
            continue
        while True:
            try:
                data = os.read(fd, 65536)
            except BlockingIOError:
                break
            except OSError:
                done = True
                break
            if not data:
                done = True
                break
            reads.append((time.monotonic() - start, data))
    with open(out, "wb") as f:
        for t, data in reads:
            f.write(struct.pack("<dI", t, len(data)) + data)
    for sampler in samplers:
        sampler.join(10)
    samples.sort()
    if len(samples) == 2:
        (t0, c0), (t1, c1) = samples
        meta["cpu"] = {"from": t0, "to": t1, "cpu_seconds": c1 - c0, "cores": (c1 - c0) / (t1 - t0)}
    stop(pid)
    os.close(fd)
    json.dump(meta, open(out + ".meta.json", "w"))
    return meta


def main() -> None:
    args = sys.argv[1:]
    out, seconds, cwd = args[0], float(args[1]), args[2]
    rest = args[3:]
    env = dict(os.environ)
    keys: list[tuple[float, bytes]] = []
    size, cpu_at = (120, 40), []
    while rest and rest[0] != "--":
        flag, val = rest[0], rest[1]
        rest = rest[2:]
        if flag == "--env":
            k, v = val.split("=", 1)
            env[k] = v
        elif flag == "--unset":
            env.pop(val, None)
        elif flag == "--size":
            c, r = val.lower().split("x")
            size = (int(c), int(r))
        elif flag == "--cpu":
            cpu_at = [float(x) for x in val.split(":")]
        elif flag == "--keys":
            t, text = val.split(":", 1)
            keys.append((float(t), text.encode().decode("unicode_escape").encode("latin-1")))
    record(out, seconds, cwd, rest[1:], env, keys, size, cpu_at)


if __name__ == "__main__":
    main()
