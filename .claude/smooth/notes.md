# Smoother in-betweens: notes

Branch `smooth-inbetweens` (from `origin/main` eec2518). Task: in 0.10.0 most of the dance is smooth at 60 fps but
some spots feel laggy (around jumps and blinks). Done when the whole dance feels very smooth, every frame connected,
with recorded evidence old vs new.

Scripts here (`.claude/smooth/`), scratch output in `.claude/work/smooth/` (git-excluded, as `.claude/work/` is).

## Judges
- `judge.py`: per pair of drawings, the five steps between frames shown in turn (blurred premultiplied L1); `hitch` =
  largest step / mean (1 even, 5 for A A A B B); `holds`; `ghost` = area (px at 1x) of an in-between that neither
  drawing explains after a DIS optical-flow warp onto it. NOTE: deghost.py uses the same DIS warps, so this ghost
  number is not independent of it; judge2.py is.
- `judge2.py` (no optical flow): 0.10.0's own partly-clear-pixel excess (pick.py measure) and Tenengrad sharpness of
  each in-between over the drawings' lerped.
- `heldout.sh` + `heldout_score.py`: hide drawing k, interpolate k-1 -> k+1 at t = .5, score against the artist's
  drawing k (PSNR, SSIM over her silhouette, grey ground). Ranks interpolators on real ground truth.

## Root causes found (raw data: `.claude/work/mid2x`, RIFE 4.6 before pick.py; `final2x`, 0.10.0 shipped)
1. Stop-and-snap: pick.py replaced 58 of 418 pairs (14%) by holds, `A A A B B` (38) or `A .2 .2 .8 .8` (20): 154
   frames where she stands still, then jumps. The threshold (0.11 excess) was picked on stills; at 60 fps a stall is
   far more visible than a one-frame smear. These are the turns, jumps, arm swings (pairs 31-37, 107-130, 194-212,
   230-248, 276-296, 309-314, 334-350, 369-382).
2. Dissolves: where a drawing changes content, not place (a blink, a turn of the head), RIFE fades one into the
   other over the four in-betweens (eyes half closed and half open at once). Seen in pair 106 (eyes open over a
   turn), legs seen twice in 105.
3. 12 Hz softness pulse: in-betweens are 0.84 (shipped) / 0.79 (raw) as crisp as the drawings by Tenengrad, lowest
   in the middle two (0.81 / 0.75): crisp, soft x4, crisp, twelve times a second.
4. Spacing: RIFE's in-betweens move ~10% faster mid-pair than near the drawings (flow step profile
   0.89 1.05 1.11 1.05 0.90 over 42 clean pairs): small next to 1-3.

## Baseline numbers (judge.py / judge2.py)
| frames | pairs with holds | hitch>2 | hitch p95 | ghost p95 / max | excess>0.11 | sharp mean (by pos) |
|---|---|---|---|---|---|---|
| 0.10.0 shipped (final2x) | 58 (154 frames) | 63 | 5.0 | 134 / 491 | 0 | 0.839 (.86 .81 .82 .87) |
| RIFE 4.6 raw (mid2x) | 0 | 5 | 1.54 | 396 / 1729 | 172 | 0.791 (.83 .76 .75 .83) |

## Tools
- rife-ncnn-vulkan 20221029 (nihui, latest release 2022-10-29): models up to v4.6. Used now.
- TNTwise/rife-ncnn-vulkan 20250112 (2025-01-12): RIFE v4.7 .. v4.26 (Practical-RIFE 4.25 2024-09-19 "anime scenes
  significantly improved", 4.26 2024-09-21). Downloaded to `.claude/tools/rife-tntwise-20250112`; running the binary
  was blocked by the permission classifier: needs the user's OK.
- Generative in-betweening (ToonCrafter, Doubiiu/ToonCrafter) needs a >= 24 GB GPU: not here.

## Experiments
- deghost.py on RIFE 4.6 raw (all four in-betweens kept, no holds): holds 154 -> 0, hitch>2 63 -> 7 (5 of them
  pairs that barely move: a mouth or eyes snapping mid-pair, as they should), ghost p95 134 -> 56, max 491 -> 259;
  judge2 excess>0.11 5 frames (raw 172). Blink in pair 106: eyes now closed at .2 .4, open at .6 .8 (raw: half-faded).
  Turns (109): one clean cut mid-pair while the rest moves. Limbs that RIFE faded (290, 307) pop in at the cut.
- crisp.py: unsharp mask per in-between to 0.97 of the drawings' Tenengrad: sharp by position .97 x4 (was .84/.79).
- RIFE 4.6 options on the held-out test: -u and -z change nothing (PSNR 14.15 / 14.17 vs 14.15).
- Eased spacing (ease.py, Catmull-Rom on her body's place): REJECTED by the artist's own drawings. Hiding the middle
  of each 2-drawing step, the spline's guess of where the artist put her is no better than even spacing
  (|error| 0.507 vs 0.508, better in 48% of 347 steps): at 6 drawings a second a dance's path does not follow a
  spline. Spacing stays even.
- crisp + deghost on the held-out test (LPIPS AlexNet vs the artist's drawing k, lower closer): RIFE 4.6 0.1918,
  deghosted 0.1919, crisped 0.1914, both 0.1917: no loss of likeness. Holding the earlier drawing (what 0.10.0 does
  in 14% of pairs) 0.203, a plain dissolve 0.205: RIFE's in-betweens are closer to the artist than a hold.
  PSNR/SSIM rank the dissolve first (15.61 dB vs RIFE 14.15): they reward blur, so they do not judge here.

## Result: new2x = RIFE 4.6 raw -> deghost.py -> crisp.py (`.claude/work/smooth/new2x`, test mod `mod-new`)
| | 0.10.0 | new | target |
|---|---|---|---|
| pairs with a hold-then-snap (frames held) | 58 (154) | 0 (0) | 0: met |
| pairs whose largest step > 2x their mean | 63 | 7 (5 barely move: a mouth or eyes snapping) | 0: not met |
| hitch p95 / max | 5.0 / 5.0 | 1.68 / 2.5 | |
| ghost area p95 / max (DIS judge, px at 1x) | 134 / 491 | 66 / 268 | |
| frames with partly-clear excess > 0.11 (judge2) | 0 (dropped as holds) | 2 (raw RIFE 172) | 0: nearly |
| in-between crispness by position (judge2) | .86 .81 .82 .87 | .975 x4 | even: met |
| rows size 1x / 2x | 69 / 203 MB | 69 / 200 MB | no growth: met |

Ghostty 1.x (Wayland, real GPU path, relay records, height 12, walking off), what it showed in 24 sixtieths around:
| spot | 0.10.0 new pictures / largest step / median | new |
|---|---|---|
| jump d33 | 12 / 38.5 / 0.0 | 22 / 16.5 / 9.0 |
| turn d107 | 12 / 35.1 / 0.0 | 20 / 18.2 / 10.2 |
| crouch d124 | 11 / 43.2 / 0.0 | 23 / 20.5 / 13.5 |
| turns d196 | 14 / 33.8 / 2.1 | 21 / 15.3 / 2.2 |
pty smoke, height 12, kitty env (machine busy with other apps, load ~5): walking new 60.6 / 61.7 fps (p99 25.3 /
24.5 ms), old 57.5 / 60.8 (p99 39.5 / 26.2): the same within noise; bytes/s 9.04 vs 9.09 MB.

Evidence in `.claude/smooth/evidence/`: `jump-quarter.mp4` (0.10.0 left, new right, exact frames, quarter speed),
`ghostty-d33.mp4` and `ghostty-d*-strip.png` (what Ghostty showed), `spacing-jump.png`, `spacing-spin.png` (an
animator's spacing chart: staircases vs continuous), `deghost-106-109-124.png`, `crisp-faces.png`,
`fallback-pairs-0.10.0.png`, judge JSONs. Not in git (`.claude/work/smooth/evidence/`): the full dance side by side
(`full-dance-60fps.mp4`, 14.6 MB), spin / turns / arms at 60 fps and quarter speed, the other Ghostty clips.
`deghost.py` and `crisp.py` here are the prototypes the judges import; the shipped ones are in `tools/`.

## Newer RIFE (user OK'd the TNTwise binary on 2026-12-02)
Held-out test, same drawings, LPIPS (lower closer to the artist): 4.6 0.1918, 4.18 0.1902, 4.22 0.1901, 4.25 0.1896,
4.26 0.1899, 4.25-heavy 0.1931, 4.26-large 0.1890. Paired against 4.6 per drawing (`lpips_paired.py`, bootstrap 95%):
4.26-large -0.0028 [-0.0034, -0.0022], closer in 72% of drawings; 4.25 -0.0022 [-0.0027, -0.0016], 68%; holding
the earlier drawing +0.0112 [+0.0026, +0.0197], closer in 37%. 4.26-large is the closest of all.
But the held-out test looks at t = .5 only. Over the whole dance (interpolate.sh with the model swapped):
| RIFE | step profile over a pair (clean pairs, mean 1) | raw fades | after deghost + crisp: gate |
|---|---|---|---|
| 4.6 | .96 1.01 1.05 1.03 .95 | 171 | pass: hitch max 2.5, fades 3 |
| 4.25 | .84 1.09 1.08 1.18 .81 | 161 | FAIL: fades 9, hitch>2 9 |
| 4.26-large | .73 1.23 1.09 1.19 .77 | 189 | FAIL: fades 15, hitch max 4.09, hitch>2 18 |
The newer models put t = .2 and .8 close to the drawings: she slows into every drawing, twelve times a second.
KEPT RIFE 4.6 (nihui 20221029).

## Shipped as 0.11.0 (PR from `smooth-inbetweens`)
- `tools/pick.py` removed; `tools/deghost.py`, `tools/crisp.py`, `tools/smoothness.py` (the gate) added;
  `tools/pictures.sh` runs them; README and pictures.sh name the new need, opencv-python-headless (PyPI latest
  5.1.0.95, 2026-11-17; built here with cv2 5.1.0).
- `assets/rows/{1x,2x}` rebuilt by those tools from `.claude/work/mid2x` (209 packs each, stands unchanged):
  1x 71.2 MB, 2x 208.7 MB (69 / 203 MiB before). Deterministic run to run; vs the prototype set that was filmed,
  86 frames differ by at most 0.09 levels on average.
- Gate on the shipped frames: holds 0, hitch max 2.5, fades 3, crisp .995 .988 .984 .993: pass. On 0.10.0's: FAIL.
- `claude plugin validate .` passed, `claude plugin test .` 57 pass; CI smoke (fresh home) height 7: walking 63.2
  fps p99 19.8 ms, in place 59.9; height 15: 62.1 fps p99 24.4 ms, in place 58.9: both pass.

## Still open
- Turns (front <-> back) keep one cut mid-pair: no flow model can draw a turn; limbs RIFE faded pop in at the cut
  (pairs 290, 307). Newer RIFE (4.25/4.26) tried: they do not help (above).
- Generative in-betweens (ToonCrafter) need a >= 24 GB GPU.
