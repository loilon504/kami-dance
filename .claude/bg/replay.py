"""Write a ptyrun record's bytes to this terminal again, as the recorded program wrote them.

The terminal's replies (to the record's queries) are not echoed: stdin is put in raw mode, no echo, and drained.
usage: python3 -I replay.py <record.bin> [--fast] [--marker TEXT]
  --fast: no waits, as fast as the terminal reads (default: the record's own timing)
  --marker: printed on a line of its own after the record, on a reset screen
"""
import os
import struct
import sys
import termios
import threading
import time
import tty


def reads(path):
    data = open(path, "rb").read()
    i = 0
    while i < len(data):
        t, n = struct.unpack_from("<dI", data, i)
        yield t, data[i + 12 : i + 12 + n]
        i += 12 + n


def drain():
    while True:
        try:
            if not os.read(0, 65536):
                return
        except OSError:
            return


def main():
    args = sys.argv[1:]
    fast = "--fast" in args
    marker = args[args.index("--marker") + 1] if "--marker" in args else "REPLAY-DONE"
    saved = termios.tcgetattr(0)
    tty.setraw(0)
    threading.Thread(target=drain, daemon=True).start()
    start = time.monotonic()
    total = 0
    try:
        for t, chunk in reads(args[0]):
            if not fast:
                wait = t - (time.monotonic() - start)
                if wait > 0:
                    time.sleep(wait)
            view = memoryview(chunk)
            while view:
                n = os.write(1, view)
                view = view[n:]
            total += len(chunk)
        time.sleep(0.5)
        os.write(1, b"\x1b[?1049l\x1b[?25h\x1b[0m\r\n")
    finally:
        termios.tcsetattr(0, termios.TCSADRAIN, saved)
    print(f"\n{marker} bytes={total} seconds={time.monotonic() - start:.1f}")


if __name__ == "__main__":
    main()
