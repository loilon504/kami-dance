"""Run a command in a pty inside the real terminal, passing every byte through and recording when the terminal took it.

Each chunk the command writes is written on to this process's stdout (the terminal); the time recorded is after that
write returns, so a terminal slow to read shows up as late times. The record has tools/ptyrun.py's format (8-byte
float seconds, 4-byte length, the bytes), so tools/meter.py and still.py read it. Stops after <seconds>.

usage: python3 -I relay.py <out.bin> <seconds> -- command args...
"""
import fcntl
import json
import os
import pty
import select
import signal
import struct
import sys
import termios
import time
import tty


def main() -> None:
    out, seconds = sys.argv[1], float(sys.argv[2])
    argv = sys.argv[sys.argv.index("--") + 1 :]
    size = fcntl.ioctl(sys.stdout.fileno(), termios.TIOCGWINSZ, b"\0" * 8)
    pid, fd = pty.fork()
    if pid == 0:
        os.execvp(argv[0], argv)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, size)
    saved = termios.tcgetattr(sys.stdin.fileno())
    tty.setraw(sys.stdin.fileno())
    start = time.time()
    t0 = time.perf_counter()
    rec = open(out, "wb")
    try:
        while time.perf_counter() - t0 < seconds:
            ready, _, _ = select.select([fd, sys.stdin.fileno()], [], [], 0.05)
            if fd in ready:
                try:
                    chunk = os.read(fd, 1 << 16)
                except OSError:
                    break
                if not chunk:
                    break
                view = memoryview(chunk)
                while view:
                    view = view[os.write(sys.stdout.fileno(), view) :]
                rec.write(struct.pack("<dI", time.perf_counter() - t0, len(chunk)) + chunk)
            if sys.stdin.fileno() in ready:
                os.write(fd, os.read(sys.stdin.fileno(), 1024))
    finally:
        termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, saved)
        rec.close()
        json.dump({"wall_start": start}, open(out + ".meta.json", "w"))
        os.kill(pid, signal.SIGTERM)


if __name__ == "__main__":
    main()
