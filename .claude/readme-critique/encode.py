"""Make the README demo from a film (film.py): a stretch of it at 60 frames a second, as animated WebP or GIF.

The film has a frame only where the screen changed; this samples it at 60 a second (each 60th shows the frame on
screen then), and the WebP encoder merges repeated frames back into one longer frame, so holds stay as long as they
were on screen.

usage: python3 -I encode.py <film.mkv> <start s> <seconds> <out.webp|out.gif> [--quality 90] [--method 6]
                            [--kmin 0 --kmax 0] [--mixed] [--fps 60] [--crop W:H:X:Y]
GIF: 50 frames a second at most (browsers slow down any GIF frame shorter than 20 ms), dithered to 256 colours.
"""
import json
import subprocess
import sys

from PIL import Image, _webp


def main() -> None:
    args = sys.argv[1:]
    film, start, seconds, out = args[0], float(args[1]), float(args[2]), args[3]
    opt = lambda name, default: args[args.index(name) + 1] if name in args else default
    if out.endswith(".gif"):
        fps = opt("--fps", "50")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-t", str(seconds), "-i", film, "-vf",
                        f"fps={fps},split[a][b];[a]palettegen=stats_mode=diff[p];"
                        "[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle", out], check=True)
        return
    fps = float(opt("--fps", "60"))
    probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                                "stream=width,height", "-of", "json", film]))["streams"][0]
    w, h = probe["width"], probe["height"]
    crop = opt("--crop", "")
    if crop:
        w, h = (int(v) for v in crop.split(":")[:2])
    enc = _webp.WebPAnimEncoder(w, h, 0xFF000000, 0, "--minimize" in args, int(opt("--kmin", "0")),
                                int(opt("--kmax", "0")), "--mixed" in args, False)
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(start), "-t", str(seconds), "-i", film, "-vf",
                           f"fps={fps}" + (f",crop={crop}" if crop else ""), "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    quality, method = float(opt("--quality", "90")), int(opt("--method", "6"))
    n = 0
    while len(buf := ff.stdout.read(w * h * 3)) == w * h * 3:
        frame = Image.frombytes("RGB", (w, h), buf)
        enc.add(frame.tobytes("raw", "RGBX"), round(n * 1000 / fps), w, h, "RGBX", False, quality, method)
        n += 1
    ff.wait()
    enc.add(None, round(n * 1000 / fps), 0, 0, "", False, quality, 0)
    open(out, "wb").write(enc.assemble(b"", b"", b""))
    print(json.dumps({"frames_in": n, "seconds": n / fps}))


if __name__ == "__main__":
    main()
