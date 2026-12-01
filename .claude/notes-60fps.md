# 60 fps while she dances in place, sharper pictures: notes

Branch `dance-60fps`. Before: in pictures (kitty, Ghostty) she walked at ~63 fps but danced in place at 12, the
music video's drawing rate.

## Source check (2026-12-01)
- Official MV: https://www.youtube.com/watch?v=Ci_zad39Uhw (Shigure Ui channel, animation gagame).
- `yt-dlp -F`: best video is 1920x1080 at 24 fps; no 30/60 fps, no 4K.
- The dancer is drawn on twos (12 drawings a second): poses held in pairs at 4:20.5 while the background moves every
  frame. No source has more drawings than `assets/png`; she is always over animated backgrounds in the MV.

## Pipeline (scripts in `tools/`, run all by `tools/pictures.sh`; binaries in `.claude/tools`, outputs in `.claude/work`, both git-excluded)
1. `upscale.sh <cugan> assets/png work/up2x`: Real-CUGAN se, noise 0, 2x (realcugan-ncnn-vulkan 20220728) through
   two-ground matting (`matte.py`: RGB on black and on white, alpha and colour back from the pair). 135 s.
2. `interpolate.sh <rife> work/up2x work/mid2x`: RIFE v4.6 (rife-ncnn-vulkan 20221029), directory mode with the first
   drawing appended and N = 5 (n + 1), so output j sits at t = j / 5. 2090 frames, 236 s on Iris Xe.
3. `pick.py work/mid2x work/final2x`: drops ghosted in-betweens (fast turns): 360 pairs keep all four, 20 keep
   t=.2/.8, 38 fall back to the drawings. Threshold 0.11 excess of partly clear pixels, picked by eye.
4. `shrink.py work/final2x work/final1x`: halved premultiplied (Lanczos) to 168 x 192 (same pixels as the first,
   by-hand run: 2090 of 2090 equal).
5. `tools/rows.py work/final{1x,2x} assets/rows/{1x,2x}`: packs of 10 (KDP1), stands per scale.
   Sizes: 1x 71 MB, 2x 212 MB (283 MB of assets, was 15 MB of rows).
Earlier tries kept out of `tools/`: Real-CUGAN noise -1 and Real-ESRGAN animevideov3 (realesrgan-ncnn-vulkan 20220424).

## Mod changes
- `PICTURE_FRAMES 2090`, `PICTURE_FPS 60`, packs of 10 read on demand (current + 2 ahead, 1 behind kept).
- 2x from height 9 (`SHARP_FROM`): this Ghostty draws a row 25 px tall, so 1x (192 px) is stretched from ~8 rows.
- Walk speed computed in 1x pixels: same on-screen speed at 2x.
- Pulse always posts every frame; dancing in place answers each post when the drawing changed. `REST_MS` 8.
- Found on the way: `$.fs.read` refuses files over 4 MiB (2x packs of 60 were 6 MB), and a failed pack was re-asked
  every tick (1.9 cores). Packs of 30 fixed the limit; packs of 10 brought walking p99 at 2x from 26.7 to 20.9 ms.

## Results (laptop i7-1355U, Claude Code 2.1.333)
pty smoke (kitty env, fresh home, 30 s):

| run | in place fps | walking fps / p99 | bytes/s | CPU cores |
|---|---|---|---|---|
| 0.9.0 h7 | 11.9 | 63.1 / 21.2 ms | 1.9 MB | 0.32 |
| new h7 (1x) | 59.7 | 63.4 / 18.4 ms | 3.4 MB | 0.48 |
| 0.9.0 h12 | 12.0 | 63.2 / 17.9 ms | 2.0 MB | 0.33 |
| new h12 (2x) | 59.5 | 62.8 / 21.3 ms | 9.6 MB | 0.67 |
| 0.9.0 h15 | 12.1 | 63.2 / 19.6 ms | 1.9 MB | 0.32 |
| new h15 (2x) | 59.4 | 62.6 / 20.9 ms | 9.5 MB | 0.69 |

Real Ghostty 1.4.0 on Wayland (GPU), through `relay.py` (time Ghostty took each byte), height 12, walking off:
0.9.0 12.0 pictures/s, new 59.0 (gap p50 16.2 ms), 9.2 MB/s.

Evidence in `.claude/evidence`:
- `smooth.png`: the same 0.2 s of the dance as Ghostty was sent it: 0.9.0 3 drawings, new 12.
- `same-drawing.png`: drawing 300 as each sent it (170x208 vs 338x416) and as shown at 300 px: Tenengrad 1939 -> 2488.
- `sharp.png`: Ghostty's own pixels (screenshots), 4 matched poses: Tenengrad +8% to +31%, face 3x.
- `ghostty-old-12.png`, `ghostty-new-12.png`: whole-window screenshots. `smooth.mp4`: side by side at 60 fps.
- Screenshots come from Ghostty on XWayland (no DRI3 here, so software GL, ~25 fps at most: a plain 60 Hz test
  showed 20-28): good for stills, not for counting frames. Frame counts come from the relay on Wayland Ghostty.

## Open
- Assets grow by ~270 MB; plugin installs clone the repo.
- 2x costs ~5x the bytes and ~2x the CPU of 0.9.0 while she is shown.
- Version 0.10.0 in plugin.json.
- `.claude/work/base` is a worktree of `main` for the baseline runs: `git worktree remove .claude/work/base`.
