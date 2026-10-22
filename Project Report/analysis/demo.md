# Live demo

A two-minute demo for the presentation: take a bracket of photos, fuse it with both
methods in MATLAB, and show how each method decided. Everything runs the authors' own
MATLAB code (Mertens through `matlab/mertens_steps.m`, which equals their
`exposure_fusion` exactly; SPD-MEF through the instrumented but otherwise unchanged
`spd_mef`), so the demo shows the same algorithms the study measured.

## Before the talk (5 minutes)

1. Take 3 photos of the same scene. On a phone: tap to lock focus and exposure, then
   set exposure compensation to −2, 0 and +2 EV (or use a camera's AEB mode). Pick a
   scene with a bright window and a dark corner. For the ghosting demo, have someone
   walk through the frame between the shots.
2. Copy them into one folder (any names; the script sorts them darkest first).
3. Open MATLAB in the repository root and do a dry run:

```
addpath('matlab');
live_demo('path/to/your/folder')
```

## During the talk

| Step | What to show | What to say |
|---|---|---|
| 1 | Figure 1: the inputs | No single photo holds both the window and the room. |
| 2 | Figure 2: Mertens cues and weights | Each pixel is scored for contrast, colour and exposure; the weights pick, pixel by pixel, the best-exposed photo. |
| 3 | Figure 3: SPD-MEF masks | Patches that disagree with the reference exposure (the moving person) are black: SPD replaces them with the reference re-toned to that exposure. |
| 4 | Figure 4: three results, linked zoom | Zoom into the moving person: Mertens and the SPD baseline show a ghost, robust SPD does not. |

Fallbacks:
- `live_demo('demo')` uses the authors' four-photo `house` sequence (static, no ghosts).
- `live_demo('data/study/deghostingiqa/Arch')` is a ready moving-people scene: Mertens
  and the SPD baseline show translucent walkers, robust SPD shows each person once. Its
  MEF-SSIM is highest for the ghosted baseline (0.972) and lowest for robust (0.938):
  the static metric cannot see ghosts, which is why the dynamic scenes are scored with
  MEF-SSIMd.

- `live_demo('demo')` (static, 4 exposures; measured: Mertens 0.30 s, MEF-SSIM 0.967;
  baseline 3.5 s, 0.958; robust 3.9 s, 0.902) also shows the static misfire live: robust
  SPD-MEF replaces 78% of the darkest photo's patches and 44% of the brightest, although
  nothing moved.

Options: `'MaxSide', 900` (default; SPD-MEF takes about 6 s at 900 px with 5 photos on
this laptop, Mertens under half a second), `'Save', 'folder'` to write every figure and
fused image, `'Score', false` to skip MEF-SSIM.

## Timings measured on this laptop (Arch, 900 × 588, 5 exposures)

| Method | Seconds | MEF-SSIM |
|---|---|---|
| Mertens | 0.40 | 0.954 |
| SPD-MEF baseline | 6.34 | 0.972 |
| SPD-MEF robust | 6.57 | 0.938 |

Robust SPD-MEF replaced 21–26 % of the patches of each non-reference exposure here
(exposure 4 of 5 was the reference).
