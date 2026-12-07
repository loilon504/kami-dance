# Known issues of 0.11.1, and generative in-betweens with ToonCrafter - notes

Branch `tooncrafter` (from `origin/main` 263818e, 0.11.1). Started 2026-12-03 on a Linux box with 8x A100 80 GB
(GPU 2 only, shared: another user's job joined it); the work log is at the end. Earlier notes, kept in history only:
`git show bdaa3d3:.claude/smooth/notes.md` (0.11.0, smoother in-betweens: causes, judges, numbers, RIFE models
tried) and `git show 867e77b:.claude/bg/notes.md` (0.11.1, background sessions). Restore the 0.11.0 judges with
`git checkout bdaa3d3 -- .claude/smooth` (heldout.sh, heldout_score.py, lpips_paired.py, judge.py, judge2.py, ...).

## Known issues of 0.11.1

From the background-session fix (0.11.1):
1. In a `claude --bg` session she is always block characters (less crisp), even with
   `CLAUDE_CODE_FORCE_TERMINAL_IMAGES`: the price of no base64 in the chat.
2. Detection reads `CLAUDE_CODE_SESSION_KIND=bg`, an internal Claude Code variable (found in the 2.1.334 binary, not
   in docs). If a later Claude renames it, the base64 comes back silently; no CI check catches it.
3. The relay bug itself is Claude Code's and is not reported yet. Other kitty images sent in a background session
   (not the mod's) may still leak: not checked.
4. Letters already printed stay until the chat redraws; whether Ctrl+L clears them was not checked.

From 0.11.0's pictures (unchanged in 0.11.1):
5. Front <-> back turns cut once mid-pair: a flow model (RIFE) cannot draw the side view that neither drawing has.
6. 7 pairs still have one step over twice their mean: 5 barely move (a mouth or eyes snapping mid-pair), a blink
   (pair 303), an arm swing (307). Limbs RIFE faded pop in at the cut (290, 307). Turns seen at d107, d109, d196.
7. 3 fades left (the gate allows 5).

Limits of the checks:
8. CI is Ubuntu only, Claude 2.1.332; Mac terminals only by hand (`docs/mac-checklist.md`).
9. On a busy machine (load ~25 on 12 cores) walking misses p99 < 25 ms; 0.11.0 does the same.

## Goal for ToonCrafter
Fix 5 and 6: for the pairs RIFE cannot do (turns, limbs popping), make the four in-betweens with a generative model
that draws what neither drawing shows. Only those pairs, not the whole dance: RIFE 4.6 + deghost + crisp stays
everywhere else. Done when the gate passes with fewer pairs over 2x their mean than 7, the turns no longer cut in
Ghostty at 60 fps, and the held-out LPIPS of the replaced pairs is no worse than RIFE's.

## ToonCrafter (checked 2026-12-02 at github.com/Doubiiu/ToonCrafter)
- "Generative Cartoon Interpolation", SIGGRAPH Asia 2024; code Apache-2.0; last push 2025-03-19. The Hugging Face
  card (Doubiiu/ToonCrafter, `model.ckpt`, modified 2024-08-01) states no license: check before shipping frames.
- 512x320 only, up to 16 frames per run (both keyframes included).
- Official: ~24-27 GB GPU memory, ~24 s on an A100 at 50 DDIM steps. Community fp16
  (`Kijai/DynamiCrafter_pruned`, `tooncrafter_512_interp-fp16.safetensors`, ComfyUI): ~12 GB. NVIDIA CUDA.
  This machine (Intel Iris Xe) cannot run it.
- README: "the success rate is not guaranteed": judge every pair it makes.
- Sketch guidance exists (ToonCrafter_with_SketchGuidance): a way to steer a turn if plain runs fail.

## How the frames are built now (`tools/pictures.sh`)
`assets/png/f0000..f0417.png`: 418 drawings, 168x192 RGBA (1x), a looping dance; pair k is drawing k -> k+1, the
last back to 0. Frame 5k is drawing k, 5k+1..5k+4 its in-betweens at t = .2 .4 .6 .8 (2090 frames).
`upscale.sh` (Real-CUGAN 2x, 336x384) -> `interpolate.sh` (RIFE 4.6) -> `deghost.py` -> `crisp.py` ->
`smoothness.py` (the gate) -> `shrink.py` (1x) -> `rows.py` (assets/rows/{1x,2x}).
Tools: nihui realcugan-ncnn-vulkan 20220728 and rife-ncnn-vulkan 20221029 (Ubuntu zips, a Vulkan GPU); python3
with numpy, pillow, opencv-python-headless.

## Things to solve first
- **Alpha.** The drawings are clear-ground. `tools/matte.py` gets alpha by running a model on black and on white
  and assuming it treats her the same on both. A diffusion model will not (sampling differs run to run), so the
  two-ground trick breaks. Options: one run on a flat key colour then a key; the same seed on both grounds and check
  the join; or alpha from the nearer drawing's warped mask.
- **Size.** 512x320 is landscape; she is 336x384 at 2x. Fit her (about 0.83 of 2x) padded into 512x320, or 1x
  scaled up, then bring the result to 2x (Real-CUGAN) and match crispness (`crisp.py`).
- **Timing.** 16 frames, t = i/15: frames 3, 6, 9, 12 are exactly t = .2 .4 .6 .8.
- **Which pairs.** Rebuild with `pictures.sh`, then `smoothness.py <final2x> --json pairs.json`: the pairs over
  2x their mean, plus the turns (107, 109, 196 area) and 290, 303, 307. Look at each before choosing.

## Judges
- `tools/smoothness.py`: must still pass (holds 0, hitch max <= 3, fades <= 5, crisp >= .95 by position).
- Held-out LPIPS (from bdaa3d3 `.claude/smooth`): hide drawing k, make k-1 -> k+1 at t = .5, compare to the
  artist's k. RIFE 4.6 scores 0.1918; a ToonCrafter pair must not be worse than RIFE on the same drawings.
- Ghostty at 60 fps (relay records, height 12) around the turns: no cut, as 0.11.0 was checked at d33, d107, d124,
  d196.

## Work log (2026-12-03/04, A100 box, GPU 2)
Scripts here (`.claude/tooncrafter/`), scratch in `.claude/work/` and downloads/envs in `.claude/tools/` (both
git-excluded via `.git/info/exclude`). `setup.sh` rebuilds the envs, ToonCrafter and its checkpoint.

- `unrows.py`: the shipped 2x frames back from `assets/rows/2x` (row sums checked), so nothing is rebuilt to start.
  The gate on them gives 0.11.0's numbers exactly (hitch>2 7, hitch max 2.5, fades 3, crisp .995 .988 .984 .993).
- Licence: the HF repo Doubiiu/ToonCrafter has a LICENSE file, Apache-2.0 (only the card has no licence field).
- ToonCrafter needs xformers (its dual-ref VAE decoder calls it unconditionally): xformers 0.0.19 for torch 2.0.0.
  ~22 s a pair (50 DDIM steps), ~27 GB.
- Ground: on green she is redrawn as another, smaller girl at every fs/cfg; on white or sky blue she keeps her look.
  Sky blue (120, 200, 255) is the key: her solid colours are >= 45 from it (white sleeves 139), the model's ground is
  flat (within 10 of its median). `key.py`: ground < 30 from it, alpha only in a 2 px band along the ground, the rest
  solid. Round trip on the drawings (no model): edge composite error ~15 levels vs ~11 for the 512x320 scaling alone.
- Settings: plain ToonCrafter (two keyframes) invents its own action between two drawings 1/12 s apart: at cfg 7.5
  a different girl, at cfg 3 (fs 24) her own look but invented poses and drift (long hair in 124, another face in 196).
  Other clip lengths (6, 11) give noise; drawings pinned at frames 5 and 10 come out blurred (not honoured).
- It animates on twos: frames (1,2) (4,5) (7,8) (10,11) (13,14) are near copies; 3, 6, 9, 12 are each their own.
- `judge_pairs.py` (the gate's per-pair numbers after crisp.py), `post.py` (residual: ToonCrafter's frames 0/15 are
  off the drawings by 1-2 levels, offset warped onto each frame; arc spacing: keep the frames nearest .2..8 of the way).
- Barely-moving pairs (65, 227, 267, 269, 317): ToonCrafter adds wobble (steps 4-14 vs RIFE 0.5-4; pair 65's total
  33 vs 8.7). Their hitch falls only because the mean rises: rejected. Content pairs kept: turns 107 108 109 124 196,
  limbs 290 307, blink 303.
- SDEdit (`toon.py --init rife16 --strength s`): start from RIFE's raw frames at t = i/15 (`rife16.py`), noised to s.
  - From raw RIFE at .5/.65: path kept, but RIFE's half-clear dissolves read as pale blue cloth on the key and the
    turns go soft (crisp min .58-.87). At .8: crisp back to RIFE's (.92-.99 min), hitch 1.15-1.32, no fades, steps
    as big as RIFE's, and real turns (107 front->side, 108 side->back, 109 back->front), a gradual blink (303) and
    arm (307): 303 2.38 -> 1.65, 307 2.07 -> 1.67, so hitch>2 would go 7 -> 5. Still off: long hair in 124, white-blue
    streaks on 196's sleeves, a messy 108.2. Sheets: `.claude/work/look/sd08-{a,b,c}.png`; table: `table.py
    .claude/work/judge-sd-all.json`.
- Held-out LPIPS (`heldout_lpips.py`, 24 drawings; RIFE at 7/15+8/15 = RIFE at .5 within 0.0001): plain ToonCrafter
  0.260 vs RIFE 0.226, +0.035 [0.012, 0.055], closer in 21%; with the residual +0.026 [0.004, 0.047]: worse. Wins
  only on some turns (110, 124, 196, 290).

- Held-out, SDEdit .8 + residual, 14 drawings next to the pairs (107-110,124,125,196,197,290,291,303,304,307,308),
  RIFE 0.309: seed 123 0.319 (+0.010 [-0.002, 0.020]), seed 7 0.318 (+0.010 [0.004, 0.016]), seed 42 0.319
  (+0.011 [0.004, 0.018]), the three averaged +0.010 [0.004, 0.017]. Split: turn drawings RIFE 0.380, ToonCrafter
  0.388 (+0.007 [0.002, 0.012], ~2%); blink and arm drawings RIFE 0.130, ToonCrafter 0.146 (+0.016 [0.003, 0.032],
  ~12%). So ToonCrafter fails "held-out no worse than RIFE", by little on turns and clearly on the blink and arm.
  Per-drawing table: `.claude/work/held-seeds.txt`.
- SDEdit from the deghosted RIFE (`rife16dg`): .65 still soft (crisp min .70-.78 on turns), .8 the same as from raw
  RIFE (crisp, hitch, the look). Dropped: the haze was a low-strength problem only.
- Seeds 123, 7, 42 at .8: picked per pair by the judge's numbers and the sheets (`.claude/work/look/seeds-*.png`):
  107 s123, 108 s7, 109 s123, 124 s123, 196 s123, 290 s42. All three seeds have flaws somewhere (124's hair, 196's
  sleeves, a smudge on 107.2's cheek).
- Re-timing RIFE (`retime.py`): RIFE's own 16 frames a pair (deghosted at their own t), keep the four nearest
  .2/.4/.6/.8 of the way by smoothness.py's steps. The blink and the hand flick come in one or two of the 16 steps
  (303: 7.73 of 31 in one step), so the four frames spread over that moment. Hitch: 303 2.38 -> 1.15, 307 2.07 ->
  1.14, and the barely-moving pairs 65 2.09 -> 1.51, 227 2.23 -> 1.50, 267 2.17 -> 1.67, 269 2.50 -> 1.79,
  317 2.18 -> 1.73; crispness kept (min >= .94). Every frame is RIFE's, so its likeness to the drawings is RIFE's.
  It does nothing for the turns' dissolve (107-290 hitch about the same).

## Candidates (full gate, `tools/smoothness.py`, on ship2x with pairs replaced; `assemble.py`)
| | hitch>2 | hitch max | fades | crisp by position | pass |
|---|---|---|---|---|---|
| shipped | 7 | 2.50 | 3 | .995 .988 .984 .993 | yes |
| D: RIFE re-timed on 13 pairs | 0 | 1.87 | 2 | .995 .988 .984 .993 | yes |
| C: ToonCrafter on the 6 turns, re-timed RIFE on the other 7 | 0 | 1.87 | 0 | .995 .989 .985 .993 | yes |
Previews (shipped | re-timed | ToonCrafter, 60 fps then a quarter speed): `.claude/work/preview/*.mp4`.
The rebuilt rows from ship2x are byte-identical to assets/rows (1x and 2x, 222 files each), so a candidate frame set
goes to rows with the existing shrink.py and rows.py.

## Round 2 (2026-12-04, goal: as smooth as possible; GPUs 2-7, GPU 1 has no Vulkan, GPU 0 is someone else's)
Judges: the gate; `judge_motion.py` (LPIPS steps: lp_hitch per pair, and a Farneback "cut", the change motion does
not explain); `accel.py` (speed change from step to step over the whole loop, at drawings and inside pairs); held-out
on all 418 drawings with `vfi.py heldout` + `heldout_lpips.py`.
- Fine re-time (`samples_rife.py` RIFE 4.6 ncnn at t = j/60 in every pair, `fine.py`): deghost each sample at its own
  t, keep the four that make the pair's five gate steps most even (minimax over every choice of four), no sample over
  the fade line (`--no-fade`), the crispest of near-even choices (`--crisp-pick`), crisp at i/5 as crisp.py.
  RIFE only (F-rife, `.claude/work/fine-rife46-nfc`): hitch max 1.78 (124, 290), p95 1.13, fades 0.
  With the six ToonCrafter turns picked the same way from their 16 frames (`--step 15 --no-deghost`), F
  (`.claude/work/cand-F`): hitch max 1.21, p95 1.13, fades 0, crisp .995 .988 .982 .992 (shipped .984 at 3: -.002);
  lp_hitch max 2.28 -> 1.52, p95 1.75 -> 1.40; turn cut 45.4 -> 39.2.
- Speed at drawings: inside pairs F has 2 speed jumps over 2x (shipped 35), but at drawings 78 (shipped 73): moves
  that start from still or stop dead. Easing (`--ease`, each pair's steps a ramp between the speeds at its drawings),
  H (`.claude/work/cand-H`): jumps 108 -> 69 in all, 63 at drawings, crisp equal to shipped, hitch max 1.83 (the
  ramp). Log ramp or a lower floor: no better.
- Step S, RIFE only: 1/60 p95 1.13, 1/30 1.19, 1/20 1.21, 1/15 1.27.
- Other interpolators, held-out on 418 drawings (`.claude/work/held-versions.txt`): PyTorch RIFE 4.6 = ncnn 4.6
  (0.0002). 4.17 -0.6%, 4.22 -0.8%, 4.25 -1.1%, 4.25 heavy +0.7%, 4.26 -0.9%, 4.26 heavy -1.4% (best). Fine re-time
  from 4.26 heavy: 12 fades after deghost.py (tuned to 4.6), gate fails. Dropped.
- GMFSS Fortuna (anime): set up (vfi env, cupy 13, softsplat patched to RawModule in setup.sh), not run: the
  permission check refused the run. Needs the user's approval.
- Hard targets: hitch max <= 1.3 yes (1.21), p95 <= 1.15 yes (1.13), fades 0 yes, crisp >= shipped no by .002 (H
  yes), held-out 5% better than RIFE 4.6 no (best 1.4%, unusable), turn cut halved no (-14%).
- Previews: `.claude/work/preview2/` (whole dance at 60 fps, shipped | F | H; six slow clips). Review page
  republished (round 2), source `review/index.html`.

## Round 3 (2026-12-04)
- Crispness as the gate counts it: `fine.py --crisp-pick` now scores each sample after crisp.py at each position i,
  at 1x, over the drawings' lerp (smoothness.tenengrad), not a 2x proxy. L (`.claude/work/cand-L0.03`, slack .03):
  hitch max 1.23, p95 1.13, fades 0, crisp .996 .989 .985 .995 (shipped .995 .988 .984 .993). --slack .06: p95 1.16.
  `--no-softer` (no frame softer than RIFE's even one) on the old proxy: no change.
- 12 more ToonCrafter seeds (SDEdit .8 from rife16, seeds 1-6, 8-13; GPUs 2-7, 2 a GPU), post.py residual + arc.
  `seeds.py`: each seed's turns re-timed into L, gated, and cut by DIS flow (deghost's, not the judge's Farneback);
  per pair the smallest DIS cut among seeds with no fade, hitch <= 1.3, crisp >= L's - .02: 107 s5, 108 s3, 109 s10,
  124 s2, 196 s13, 290 s4 (`.claude/work/seeds/seeds.json`). M (`cand-M`): gate as L (crisp .988 at 2), Farneback
  turn cut 45.4 -> 32.9 (-27%). A typical seed alone: 35.2 (-22%); the best seed per pair by Farneback itself 28.8
  (-37%). Sheet `.claude/work/look/seeds-M.png`: no new flaw seen at sheet size.
  Bug met: `cp -al` then cv2.imwrite writes through hard links; seeds.py unlinks the turn frames first, L restored.
- N (`cand-N`): M eased (`--ease ... --ease-cap 1.3`: the ease, but no choice with a gate hitch over 1.3): hitch max
  1.30, p95 1.28, speed jumps > 2x 83 -> 71 (69 where pairs meet).
- RIFE 4.6 flow scale / ensemble (`vfi.py --scale --ensemble`), held-out 418: scale 2 +1.1%, .5 +1.9%, ensemble
  -0.3%, both +0.8%. Dropped.
- Fine-tuning RIFE 4.6 on the drawings (`finetune.py`, 4-fold block CV, margin 3, held-out per checkpoint): every
  variant worse, more with training. L1 on gaps up to 3, lr 2e-5/1e-4: +87% to +100% (blocky blur,
  `.claude/work/look/ft-check.png`); gaps 1:1 lr 5e-6: L1 +3.6% at 250 steps to +36%; + VGG LPIPS: +1.0% to +4.1%;
  gaps 1:1,1:2,2:1 + VGG: +1.6% to +6.5%. Dropped: too few examples, too far apart.
- Hard targets with M: hitch max yes (1.23), p95 yes (1.13), fades yes (0), crisp yes; held-out 5% no (best usable
  RIFE is 4.6 itself); turn cut halved no (-27%). GMFSS still not run (needs the user's approval).
- Previews `.claude/work/preview3/` (shipped | M | N). Review page republished (round 3).

## Round 4 (2026-12-04)
- Dense turns (`dense.py`): RIFE 4.6 (PyTorch) between each two of ToonCrafter's 16 frames at 1/4, 1/2, 3/4: 59
  samples a turn, re-timed like every other pair (`seeds.py --dense`, fine.py --step 60 --no-deghost --no-fade
  --crisp-pick), best of 15 seeds by DIS cut: 107 s11, 108 s3, 109 s10, 124 s12, 196 s13, 290 s4
  (`.claude/work/seeds-dense/seeds.json`). O (`cand-O`): gate p95 1.12, max 1.23, fades 0, crisp .996 .988 .985 .995;
  turn cut 31.4 (-31%; median seed 33.5, best by Farneback itself 27.6). Sheet `.claude/work/look/seeds-O.png`.
- The cut is spread now: largest of a turn's five step cuts over their median, shipped 2.2-3.6x, M 1.07-1.34x,
  O 1.04-1.23x. The sum per turn grew (shipped 15-21, O 19-27): the turn's change is drawn, not dissolved in one step.
  Halving the largest step would need a turn drawn with less change in it, not a better pick.
- P (`cand-P`): N's eased RIFE pairs with O's turns: hitch max 1.30, p95 1.28, speed jumps 72 (70 where pairs meet).
- FILM (github.com/dajes/frame-interpolation-pytorch v1.0.2 film_net_fp32.pt, sha256 f810cada..., Apache-2.0,
  repo 33bf477) downloaded to `.claude/tools/film`; running it (vfi.py `film`, not added) was refused by the
  permission check, as GMFSS was. Both need the user's approval.
- Previews `.claude/work/preview4/` (shipped | O | P). Review page republished (round 4).

## Round 5 (2026-12-04)
- Held-out timing (`timing.py`, `timing_learn.py`; RIFE 4.6 PyTorch at t = .10 .. .90, `vfi.py --t`): the best t per
  drawing (looking at it) is 29% closer than t = .5 (17.5% within .3-.7); oracle t at the grid ends for 73%. A rule
  from the neighbours' speeds: +1.5% (worse). A ridge regression on neighbour-only features (steps j-4..j-1 and
  j+1..j+4, step j-1 -> j+1, RIFE's guess's distance to each neighbour per t), block CV, margin 3: -6.5..-7.0% (t .3-.7)
  and -10..-12% (t .1-.9) over K 4/6/8 and ridge .3-10, every 95% interval excluding 0. Meets the held-out target as
  stated, but it is timing, not a better in-between: no shipped frame changes.
- Plain ToonCrafter (no init), 14 seeds (`toon/plain-s*`), dense + pick: turn cut 47.7 (median seed 50.6). Dropped.
- Drawings moved (`retime_drawings.py`): drawing k at 5k + o_k, |o_k| <= 2, loop length kept; DP over the loop on
  the change of log speed (path from O's five frames / frames) between moving pairs, + .01 o^2; a pair may take a
  length only if its best hitch there is <= max(its best at 5, 1.2) + .02 (`feasible`, every-other sample past 5
  frames); in-betweens as fine.py (hitch over every choice, no fade, crispest at each frame's place within slack
  .03, or any choice up to hitch 1.1: --slack-abs); turns: least DIS cut among choices even enough (--turn-cut).
  Judge for any pair length: `judge_frames.py` (same numbers as the gate on 5-frame sets); `turn_cut.py`.
  V2 (`cand-V2`, times `cand-V2.times.json`): 270 drawings moved (52 -2, 75 -1, 83 +1, 60 +2), pairs of 3-8 frames;
  hitch max 1.26, p95 1.15, fades 0; LPIPS speed jumps > 2x 110 (shipped) / 83 (O) -> 53, at drawings 74 / 82 -> 44,
  p95 there 4.51 / 4.81 -> 2.73; gate speed jumps 163 / 163 -> 78; turn cut 45.4 / 31.4 -> 25.2 (-44%).
  Crisp by the gate's bins .996 .985 .986 .994 (pos 1 -.003 vs shipped); against shipped's curve at the same t:
  frames -.0004, per pair +.0022 [.0006, .0037]. LPIPS hitch per pair p95 1.45, max 1.86 (O 1.40, 1.60).
  Also tried: Q (minimax only: pair 123 hitch 1.5), R/S/T (feasibility, slack .06: p95 1.18), U2 (sharpening
  ceiling 2.0: +.001), W3 (shift 3: no better), X3 (turns >= 7 frames: turn cut 24.3, p95 1.18, turns 40% slower).
- FILM downloaded, not run (permission check). GMFSS likewise.
- Previews `.claude/work/preview5/` (shipped | O | V2, plus drawings 14-20). Review page republished (round 5).

## Round 6 (2026-12-04)
- Load: the user reniced my jobs mid-round (shared server, 142 logins); from then on `nice -n 19`, pools of 32.
- Ease (`retime_drawings.py --ramp 1.15 --ramp-hitch 1.15 --ramp-soft .02`, V2's times via `--times`): each moving
  pair's steps shaped like a log-speed ramp from sqrt(v_prev v) to sqrt(v v_next), flattened to max/mean <= 1.15
  (`ramp`); among choices with hitch <= 1.15, the one nearest that shape (largest |log| miss, within slack .03),
  summed crispness at most .02 under the even choice's, crispest. Without the floor: crisp -.001/-.002 per position;
  floor 0: speed jumps 46. With .02: LPIPS speed jumps 53 -> 37, inside pairs 9 -> 3.
- Turns (`turn_seeds.py`): 30 more SDEdit .8 seeds (14-43) and 12 at .9 (`toon/sd0.9-s*`), post + dense: 56 dense
  sets. Each turn re-picked at its frame count in the set: retime_drawings.run with --turn-cut per seed; kept the
  least DIS cut with hitch <= 1.28 (fine.small), smallest step >= .6 of the mean (`--stall`: the old 124 pick had a
  first step .043 then .193 LPIPS, a 4.5x lurch the gate's max/mean does not see), crispness mean within .01 and
  min within .03 of the base set's. Strength .9: median DIS cut higher than .8 on all six turns, none picked.
  Hitch 1.3 cap gave 107 a gate hitch of 1.3011 (over 1.3): 1.28 used.
- Z (`cand-Z28`; seeds 107 s19, 108 s3, 109 s5, 124 s33, 196 s27, 290 s4; `cand-Z28.seeds.json`): hitch max 1.27
  (exact 1.2734), p95 1.15, fades 0, crisp bins .996 .984 .985 .993 (pos 1 -.004 vs shipped; vs shipped's curve at
  the same t -.0011 per frame, +.0011 per pair [-.0004, .0026]); LPIPS speed jumps > 2x 38 (at drawings 35, p95
  2.68; inside max 2.40), gate speed jumps 63; turn cut 22.9 (-49.6%; 22.7 needed).
  Also tried: Y2 (re-planned with turns >= 6 frames: 109 got 7, turn cut 23.6), Z6 (V2 times, drawings 109 and 110
  a frame later so 108 has 6: turn cut 22.8, p95 1.16).
- Held-out placing (`heldout_place.py`, then `vfi.py ... --t-json`, `heldout_lpips.py`, 418 drawings): hide j, span
  j-1..j+1 as one 10-frame pair, frame at its time middle by rule: t .5 .1917; half the path (even steps) .1913
  (-0.2%, [-.0009, .0001]); ramp 1.15 .1922 (+0.2%, [-.0003, .0012]); ramp 1.3 +0.7% [.0003, .0025]; free ramp
  +1.9% [.0015, .0057]. The artist does not space drawings for steady speed; the mild ease is within noise.
- Held-out, learned timing held to the gate (`timing_learn.py --write-cv`: K 6, ridge 1, each drawing's t from the
  fold that never saw it; `heldout_place.py --learned`: as a share of the span's path, clipped to what even steps
  of hitch <= c allow, the middle within c/2 of either end): t .5 .1917; learned within hitch 1.15 .1864 (-2.8%,
  [-.0069, -.0037]); within 1.3 .1815 (-5.3%, [-.0131, -.0074]); free .1714 (-10.6%). So a placing the gate allows
  (hitch <= 1.3) meets the 5% held-out target on two-pair spans. Applying it inside one pair needs the spacing to hold
  at half the scale, which no drawing can check (none lies inside a pair); not built into a set.
- Pooled seeds per turn (`turn_pool.py`: the 4 best seeds' samples together, switching seed where DIS says it is
  cheap; bands around a step size, real hitch <= 1.28 / stall >= .6 checked): one switch only (124, s22 -> s33), no
  smaller DIS cut than one seed; turn cut 23.6 (the band search is approximate: 107 came out worse). Dropped.
- Previews `.claude/work/preview6/` (shipped | V2 | Z), sheets `look/turns-Z*.png` (108's middle frame mixes face
  and back of head, a small orange speck). Review page republished (round 6).

## Round 7 (2026-12-04)
- Seeds: 48 more at .8 (s44-s91) and 12 at .75 (`toon/sd0.75-s*`, dense `dense-sd0.75-s*`), then 36 more at .75
  and 24 at .8 (s92-s115): 176 dense sets (116 at .8, 48 at .75, 12 at .9).
- Doubled objects: seed s45 (picked for 290 at 116 seeds, turn cut 22.6) draws her backpack twice across the
  middle frames (a dissolve between two places; both flows took it as motion). `doubles.py`: large dark-blue blobs
  (>= max(600, a quarter of the drawings' largest)) per in-between vs the two drawings; `turn_seeds.py --no-double`.
  At 116 seeds it drops 7 of 39 ok seeds on 108, 12 of 29 on 109, 8 of 18 on 290.
- Winner's curse: at 176 seeds DIS picked s104 for 107 (DIS 2.813 vs s19 2.863) and .75-s33 for 124; Farneback:
  107 3.48 -> 3.85, 124 3.98 -> 3.76; turn cut 23.1. More seeds no longer help a DIS pick; picking by Farneback
  would be picking by the judge. Pooled seeds (`turn_pool.py`): no cheaper switch than one seed. Ease into holds
  (`--ramp-still`): 39 jumps vs 38.
- Exact hitch p95: V2 1.1504, Z28 1.1519, Z3 1.155 (all shown as 1.15/1.16 rounded); 20 of 382 moving pairs over
  1.15 where 19 are allowed. The ease cap (--ramp-hitch 1.13) did not move it (1.1548). `fixup.py`: for RIFE pairs
  near the line, every choice measured as the gate will (crisped at its place, 8-bit, 1x, blurred); 14 of 23
  improved, but pair 9 (1.255 -> 1.229 by the gate) got a 3x LPIPS step inside; kept only the 9 that went under 1.15.
- Z (`cand-Z5g`: V2 times, ease 1.15 / soft .02, turns 107 s19, 108 .75-s3, 109 s5, 124 s33, 196 s27, 290 s4, 9 RIFE
  pairs re-picked by the gate's measure): hitch max 1.2734, p95 1.149, fades 0, crisp bins .996 .984 .985 .993 (vs
  shipped's curve -.0011 per frame, +.0011 per pair [-.0004, .0026]), LPIPS speed jumps 37 (at drawings 34, inside 3,
  inside max 2.40), gate jumps 65, turn cut 22.9 (-49.6%).
- Held-out with the learned spacing held to the gate (above, Round 6): -5.3% at hitch <= 1.3 meets the 5% target for a
  placing the gate allows on two-pair spans; not put into Z (scale, and p95).
- Two flows to pick seeds (`raft_cut.py`: torchvision raft_large, weights from download.pytorch.org; RAFT cut along
  each ok seed's picked frames; score DIS/min + RAFT/min): 107 s19, 108 s3, 109 s5, 124 .75-s33, 196 s27, 290 .75-s4
  (RAFT 6.04 vs s4 6.83; DIS prefers s4). Farneback: 124 3.98 -> 3.76, 290 3.82 -> 4.26; turn cut 23.1. The three
  flows disagree by about as much as the targets' last 0.2-0.4: halving (22.7) is within their disagreement now
  (22.6 by one seed set, 22.9, 23.1 by others). Z stays cand-Z5g.
- Motion-compensated temporal filter on the turns (`temporal.py`: each in-between blended .6 / .2 / .2 with its
  neighbours warped onto it by DIS, premultiplied, re-crisped): turn cut 22.9 -> 20.3 (w .2, one pass), 18.2 (w .25,
  two passes); crisp and fades unchanged, no doubled backpack; hitch max 1.30 / 1.33. By eye at 2x
  (`look/temporal-1to1.png`): ghosts, a faint second foot in 290, see-through hair strands in 124, double edges on
  196's arm. The cut falls because pops turn into dissolves that a flow can explain: it games the judge. Rejected;
  any future cut win needs a look at 2x for ghosts.
- Previews `.claude/work/preview7/` (shipped | V2 | Z). Review page republished (round 7).

## Status (2026-12-07): shipped as 0.12.0
Z = cand-Z11 went into assets/rows (rows.py on its 2x frames and shrink.py's 1x; rebuilding the shipped frames the
same way gave byte-identical rows first) and its drawing times into assets/times.json. tools/smoothness.py takes
`--times` (pairs of 3 to 8 frames; with no --times its numbers are byte-identical to before); Z11 passes it with
assets/times.json (hitch p95 1.15, max 1.26, fades 0, crisp .999 .996 .996 .997) and fails without (5-frame windows
cut across the moved drawings: hitch max 4.96). tools/pictures.sh still builds 0.11's RIFE-only frames. The user
chose Z, no learned timing; GMFSS and FILM run and not used. Work data (.claude/work, .claude/tools) deleted.

## Round 8: FILM and GMFSS (run with the user's go-ahead), the whole dance side by side

- `vfi.py film` (TorchScript film_net_fp32.pt), `vfi.py gmfss-union|gmfss-base`. Held-out at t = .5 on all 418
  drawings, vs RIFE 4.6 (.1917): FILM .1900, -0.9% [-1.4%, -0.4%], closer in 69%; GMFSS union +0.3%, base +2.1%.
- FILM's 59 samples a pair (`samples/film-s60`, GPUs 2-7, ~8 min). Z's recipe on them with Z's turn frames
  (cand-ZF): hitch p95 1.287, max 3.28 (pair 382), crisp at position 1 .971 (Z .996), LPIPS speed jumps 88 (Z 37).
  FILM alone on the turns (cand-ZFF, no ToonCrafter): turn cut 46.2 (RIFE 45.4). FILM's in-betweens are less even
  across t than RIFE's: its held-out gain at t = .5 does not survive as frames. Z keeps RIFE.
- Previews `.claude/work/preview8/`: original (drawings only, each held 5 frames: `.claude/work/original12`) |
  before (shipped) | after (Z); the whole dance at 60 fps and at half speed, and the six close-ups. `preview.py` gained
  `--base-label`, `--slow-only` and wraps round the loop. Page republished (round 8), the reel first.
- Iterative SDEdit on the turns (`refine.sh`): ToonCrafter redraws each turn's chosen 16 frames (post.py's all/)
  from light noise, strengths .3 / .45 / .6, seeds 1-6 (18 runs, GPUs 2-7, ~6 min), then post.py + dense.py; turn
  pick as before (`turn_seeds.py --hitch 1.28 --stall .6 --no-double`) among the 18 and Z's own seeds -> cand-Z10:
  108 rfZ.6-s4, 124 rfZ.45-s3, 290 rfZ.6-s6, the rest kept. Farneback turn cut 22.9 -> 22.6 (halving met, -50.2%);
  RAFT (did not pick) 38.57 -> 37.9; 124 better on both (3.98 -> 3.56, 7.79 -> 7.10), 290 split (3.82 -> 3.98,
  6.83 -> 6.75), 108 flat. Judge: hitch max 1.2734 -> 1.2571, p95 1.149 (exact) both, fades 0, crisp bins .996 .984
  .985 .994, LPIPS speed jumps 37 -> 36 (inside 3 -> 2), gate speed jumps 65 -> 64; crisp vs Z per frame +.0003.
  By eye at 2x (`look/refine-Z10-zoom.png`): 124 cleaner (backpack in every frame, stray lines gone), 290 backpack
  no longer drops out, 108 a little softer in the face by eye though crisper by tenengrad.
- Crisp at 1x (`crisp1x.py`): the position-2 deficit (.984 vs shipped .988) was Z's frames at t = .43 / .5 (pairs of
  4-8 frames), where RIFE is softest: crisp.py's 2x mask (sigma 1.2) hits its 2x target (.97) but leaves them .91-.97
  at 1x. Each in-between under .99 of the drawings' 1x Tenengrad lerp gets a further unsharp mask at sigma 2.4 (2x
  px; 1.2 at 1x), amount by bisection, at most .6; turns skipped. 527 frames, amount p50 .02, p95 .23, 3 at the cap.
  cand-Z11: crisp .999 .996 .996 .997 (shipped .995 .988 .984 .993), hitch p95 1.1493, max 1.2571, fades 0, LPIPS
  hitch p95/max 1.446/1.866 -> 1.453/1.874, speed jumps 36 (inside 2), gate 64, turn cut 22.6. Tried: turns sharpened
  too (cut 22.6 -> 23.3, rejected); cap 1.0 (frame 596, a RIFE ghost, drawn into sharper double lines). By eye at 1x
  (`look/crisp1x-1x.png`): no halos.
- Status: Z = cand-Z11 (round 8). Previews `.claude/work/preview10/` (original | before | after Z11), page republished.
  Hard targets: all met except held-out 5% (needs the learned timing, which the user chose not to build).

