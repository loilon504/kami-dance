"""A plain 60 Hz animation for checking the film pipeline: a bar that moves one cell a frame, nothing else."""
import sys
import time

sys.stdout.write("\x1b[2J\x1b[?25l")
start = time.perf_counter()
n = 0
while time.perf_counter() - start < 60:
    col = n % 100
    sys.stdout.write(f"\x1b[10;1H\x1b[2K\x1b[10;{col + 1}H\x1b[7m      \x1b[0m frame {n:6d}")
    sys.stdout.flush()
    n += 1
    time.sleep(max(0.0, start + n / 60 - time.perf_counter()))
