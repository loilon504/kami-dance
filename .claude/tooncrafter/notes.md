# Known issues of 0.11.1, and generative in-betweens with ToonCrafter - notes

Branch `tooncrafter` (from `origin/main` 263818e, 0.11.1). Not started: these notes are what a session on another
machine (one with an NVIDIA GPU) needs to pick the work up. Earlier notes, kept in history only:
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
