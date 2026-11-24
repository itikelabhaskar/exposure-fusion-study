# Can we trust the metrics?

Extension analysis. All scores from the official MATLAB code of each metric, on images
from the authors' MATLAB code (`scripts/explore.py`); numbers in
`results/explore/analysis.json` and `results/explore/colour_check.json`. How each metric
is defined is on Datasets and metrics.

## 1. Agreement with people (DeghostingIQA)

Human opinion scores (MOS) exist for the database's 9 published deghosting methods on 20
scenes (179 images; one is corrupt upstream). For each scene we rank the 9 methods by the
metric and by MOS and take the Spearman correlation, then average over scenes.

| Metric | Within-scene agreement (mean Spearman, 20 scenes) | Pooled over all 179 images |
|---|---|---|
| MEF-SSIMd | **0.736** | 0.543 (p < 1e-14) |
| MEF-SSIM | 0.214 | 0.059 (p = 0.43, no agreement) |

- MEF-SSIMd reproduces its paper's agreement (0.730 published, 0.7362 here and in the
  team's M4 check). It is good at ranking methods **within** a scene, weaker across scenes.
- MEF-SSIM, a static-scene metric, barely agrees with people on moving scenes.

## 2. The static metric rewards ghosts

On the same 20 moving scenes MEF-SSIM ranks robust SPD-MEF **last in 19 of 20**, while
MEF-SSIMd ranks it **first in 20 of 20**, and the images agree with MEF-SSIMd (ghosted
people and animals in Mertens and the baseline; see Moving objects). Example, `Arch` (the
title-slide scene): MEF-SSIM 0.954 Mertens, 0.972 baseline, 0.939 robust; MEF-SSIMd 0.842,
0.838, 0.983.

![The same 20 moving scenes scored by the static and the dynamic metric](figures/dynamic_two_metrics.png)

Why: where the input structures disagree, MEF-SSIM lowers its weighting exponent, so the
"desired" patch is a blend of them; a blend (a ghost) matches it best, and a method that
commits to one exposure is penalised. This is the motivation the MEF-SSIMd paper gives,
and it also explains part of robust SPD-MEF's deficit on static pairs (Failure cases).

## 3. Both metrics are colour-blind (tested)

Both metrics convert the inputs and the result to grey first. We tested what that means:
for five fused outputs we scored the output itself, a **fully black-and-white copy** of it,
and a copy with the hue rotated by 120° (luma kept, then clipped to the RGB gamut).

| Scene · method · metric | Original | Black-and-white copy | Hue rotated |
|---|---|---|---|
| Balloons · Mertens · MEF-SSIM | 0.9371 | 0.9371 | 0.9326 |
| Memorial · robust · MEF-SSIM | 0.7689 | 0.7689 | 0.7598 |
| ArtistPalette · baseline · MEF-SSIM | 0.9931 | 0.9931 | 0.9927 |
| P1_8 (SICE) · Mertens · MEF-SSIM | 0.9920 | 0.9920 | 0.9703 |
| Lady · robust · MEF-SSIMd | 0.9454 | 0.9454 | 0.9389 |

A black-and-white image scores exactly the same as the colour result. The small drops for
the hue rotation come only from gamut clipping changing the luma. So robust SPD-MEF's false
colour (Memorial, Window2), any colour cast, and the colour effect of Mertens' saturation
cue are invisible to every score in this project.

## 4. Built from the method it judges

MEF-SSIMd uses a reference exposure, histogram matching to build consistent images, and
strength weighting with p = 4: the same ingredients as robust SPD-MEF (both from the same
group). It is therefore expected to favour robust SPD-MEF's outputs. The direction of the
dynamic result is confirmed by eye on every scene; its size (0.963 vs 0.829) is probably
inflated.

## 5. What we can and cannot claim

| Claim | Trust |
|---|---|
| Robust SPD-MEF removes ghosts that Mertens and the baseline show | High: metric, human-agreeing metric, and visual check all agree |
| Mertens ≈ SPD-MEF baseline on static scenes | High for grey-level structure; colour untested by any metric |
| Robust SPD-MEF is worse on static two-exposure pairs | Medium-high: lost detail and false colour are visible; part of the size is the metric's preference for blends |
| Size of the dynamic gap | Medium: MEF-SSIMd shares SPD-MEF's design |
| Small differences (< 0.003) from hyperparameters | Low: within metric noise; not visible |
| Anything about colour | Not measured |
