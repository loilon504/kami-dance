"""Film the README demo: a real Ghostty window on GNOME Wayland (GPU), filmed by Mutter's screen cast, lossless.

Opens Ghostty on demo_run.py, finds its cells on the screen (demo_run.py paints them magenta and waits), starts
filming that area, lets claude start, and closes the window when done. The one whole-screen still used to find the
window is deleted once read.

usage: python3 -I film.py <mod dir> <size> <out dir> <seconds> [--cols 108] [--rows 34] [--key T:TEXT ...]
Writes <out dir>/film.mkv (timestamps as Mutter painted), <out dir>/area.json, and demo_run.py's demo.bin, kami.log.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent


def main() -> None:
    args = sys.argv[1:]
    mod, size, out, seconds = Path(args[0]).resolve(), args[1], Path(args[2]).resolve(), float(args[3])
    opt = lambda name, default: args[args.index(name) + 1] if name in args else default
    cols, rows = opt("--cols", "108"), opt("--rows", "34")
    keys = [a for i, a in enumerate(args) if i and args[i - 1] == "--key"]
    out.mkdir(parents=True, exist_ok=True)
    go = out / "go"
    go.unlink(missing_ok=True)
    for f in ("film.mkv", "demo.bin", "kami.log"):
        (out / f).unlink(missing_ok=True)
    run = ["python3", "-I", str(HERE / "demo_run.py"), str(mod), size, str(out), str(go), str(seconds)]
    for k in keys:
        run += ["--key", k]
    env = {**os.environ, "ANTHROPIC_API_KEY": "sk-ant-not-a-real-key-0000000000"}
    ghostty = subprocess.Popen(["ghostty", "--config-default-files=false", "--gtk-single-instance=false", f"--class=kami.readme.film{os.getpid()}",
                                f"--window-width={cols}", f"--window-height={rows}", "-e", *run],
                               env=env, stdout=open(out / "ghostty.log", "w"), stderr=subprocess.STDOUT)
    try:
        area = None
        for _ in range(20):
            time.sleep(0.5)
            still = out / "screen.png"
            subprocess.run(["python3", "-I", str(HERE / "screencast.py"), "--still", str(still)], check=True)
            r, g, b = Image.open(still).convert("RGB").split()
            still.unlink()
            magenta = ImageChops.multiply(ImageChops.multiply(r.point(lambda v: 255 * (v > 250)),
                                                              g.point(lambda v: 255 * (v < 5))),
                                          b.point(lambda v: 255 * (v > 250)))
            box = magenta.getbbox()
            if box and (box[2] - box[0]) * (box[3] - box[1]) > 10000:
                area = [box[0], box[1], box[2] - box[0], box[3] - box[1]]
                area[2] -= area[2] % 2
                area[3] -= area[3] % 2
                break
        if not area:
            sys.exit("no magenta window on screen")
        (out / "area.json").write_text(json.dumps({"x": area[0], "y": area[1], "w": area[2], "h": area[3]}))
        print(f"film: area {area}", file=sys.stderr)
        cast = subprocess.Popen(["python3", "-I", str(HERE / "screencast.py"), str(out / "film.mkv"),
                                 str(seconds + 1.5), *map(str, area)])
        time.sleep(1.0)
        go.touch()
        start = time.time()
        (out / "go.time").write_text(f"{start:.6f}\n")
        cast.wait()
    finally:
        time.sleep(0.5)
        ghostty.terminate()
        try:
            ghostty.wait(timeout=5)
        except subprocess.TimeoutExpired:
            ghostty.kill()


if __name__ == "__main__":
    main()
