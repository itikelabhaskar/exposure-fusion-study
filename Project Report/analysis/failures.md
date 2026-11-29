# Failure cases: where each method breaks, and why

Extension analysis (not in the proposal). Every image and score here comes from the
authors' own MATLAB code run per scene (`scripts/explore.py`), scored with the official
MATLAB metrics; numbers from `scripts/analyze_extensions.py`
(`results/explore/analysis.json`). The images were inspected by eye, scene by scene, in
the dashboard's scene explorer; every scene named below can be opened there (search box,
or Failure cases only).

The team's own study runs and these MATLAB runs agree to at least 79.6 dB (SPD-MEF) and
53.7 dB (Mertens) on all 100 MEFB pairs, with identical study means
(`Project Report/analysis/crosscheck.md`), so this analysis describes the same results as the report.

## 1. Robust SPD-MEF on static two-exposure pairs (MEFB)

The report's main surprise: on 100 static pairs, robust SPD-MEF averages 0.9400 MEF-SSIM
against 0.9770 for its own baseline, and is below the baseline on **97 of 100** pairs.

**What drives the loss.** Spearman rank correlations over the 100 pairs, with the loss
taken as robust − baseline:

| Factor | ρ | p |
|---|---|---|
| Share of the non-reference exposure's patches that robust replaced | −0.58 | 2e-10 |
| Brightness gap between the two exposures (mean luma, bright − dark) | −0.32 | 0.001 |
| Camera shift measured by the team's alignment screen (ECC and SIFT agree) | −0.16 | 0.12 (n.s.) |

- The replaced share itself rises with the brightness gap (ρ = +0.42): with one very dark
  and one very bright photo, few patches look alike, so the structure test rejects most of
  the second exposure. In `road` it replaces 99.6% and in `building` 97%.
- Camera shift is not significant on its own, but it adds to the problem: the 36 pairs
  with a measured shift above 0.5 px lose −0.053 on average and replace 51% of patches,
  the 61 aligned pairs lose −0.027 and replace 38%.
- **Not the cause:** which exposure is the reference. The reference is the dark photo in
  62 pairs and the bright one in 38; the loss is −0.035 and −0.040 respectively, and its
  correlation with the reference's brightness is ρ = −0.11 (n.s.).

**Mechanism.** A rejected patch is taken from the synthetic exposure, which is the
reference re-toned by histogram matching. With only two photos this means the fused patch
carries one photo's information twice: whatever the reference lost to clipping or noise
is gone. The consistency test was designed for motion; on a static pair it cannot tell
motion from a large exposure difference or a small shift, so it rejects good detail.

![Robust SPD-MEF minus its baseline on MEFB, against the exposure gap and the share of patches replaced](figures/mefb_robust_loss.png)

**What it looks like** (worst robust scenes, inspected; click a name to open it):

| Scene | Robust | Baseline | What is visible |
|---|---|---|---|
| [road](explorer.html#/mefb/road) | 0.698 | 0.967 | blotchy, flat trees; 2.3 px camera shift |
| [building](explorer.html#/mefb/building) | 0.726 | 0.964 | detail of the bright exposure gone; 3.4 px shift |
| [Window2](explorer.html#/mefb/Window2) | 0.746 | 0.950 | magenta and green speckle inside the window |
| [Memorial](explorer.html#/mefb/Memorial) | 0.769 | 0.957 | shadows turn green (false colour) |
| [Lamp](explorer.html#/mefb/Lamp) | 0.813 | 0.959 | hard halo around the bulb |

The false colour (Memorial, Window2) comes from substituted patches made by stretching a
very dark reference: its colour noise and 8-bit steps are amplified. MEF-SSIM, which reads
grey levels only, sees the lost detail but not the colour.

## 2. Mertens' failures on static scenes

Mertens has no catastrophic static failure (worst MEF-SSIM 0.933); its weak scenes share
three visible problems:

| Scene | Mertens | SPD baseline | What is visible |
|---|---|---|---|
| [sculpture](explorer.html#/mefb/sculpture) | 0.933 | 0.965 | the dark bronze stays murky: well-exposedness rewards the bright background |
| [Balloons](explorer.html#/mefb/Balloons) | 0.937 | 0.976 | a dark band across the sky: its low frequencies come from the dark photo (large-scale brightness reversal) |
| [Chair](explorer.html#/mefb/Chair) | 0.947 | 0.926 | glow halos around both lamps (all methods) |
| [Window2](explorer.html#/mefb/Window2) | 0.950 | 0.950 | flat, low-contrast interior |

Mertens' score falls slightly as the brightness gap grows (ρ = −0.32), as expected when
two extreme photos must cover the whole range. `sculpture` is also the one pair where
OpenCV's MergeMertens differs from our implementation (float32 saturation on grey pixels;
see the validation report).

**Diagnostics agree.** Over all 100 MEFB pairs Mertens' outputs are darker (mean grey
level 0.452 vs 0.496 for the SPD-MEF baseline) and have about 3.5 times as many near-black
pixels (2.7% vs 0.8% at or below 0.02): with only two extreme exposures it keeps more
crushed shadow. With five exposures (SICE) the difference disappears (0.8% vs 0.7%).
Robust SPD-MEF has the highest Laplacian variance (0.0215 vs 0.017 for the other two),
consistent with the noise its synthetic replacements bring in. (Benchmarks page,
Output diagnostics.)

## 3. SPD-MEF baseline

The baseline never collapses on static data (worst 0.926, `Chair`). Its typical artefact
is a light rim along strong edges against bright backgrounds (visible around the
sculpture's outline) and lamp halos shared with Mertens.

## 4. Possible small motion in MEFB

A visual check of all 100 pairs (bright exposure next to the histogram-matched difference)
found local changes that camera shift does not explain in 8 pairs: waves (Sky, crete,
hyderPark, tianchi), a fountain (Night), foliage in wind (Stream), people (uk_01) and a
boat (Venice). They are tagged in the explorer; MEFB is otherwise a static benchmark.

## 5. Five exposures (SICE, 30 scenes)

With five exposures there is no collapse. Means from the authors' MATLAB code: Mertens
0.9861, SPD-MEF baseline 0.9849, robust 0.9802, identical to four decimals to the team's
exposure study, a second independent check.

- Robust is still below its baseline on 23 of 30 scenes, but only by −0.005 on average,
  and again in proportion to the share of patches it replaces (ρ = −0.51, p = 0.004).
  With five photos a rejected patch still has three other exposures behind it, so the
  replacement costs little.
- The three methods share their weakest scenes (P1_309, P1_294, P1_78). Inspected:
  - **P1_309**, a bare ring lamp facing the camera: every method keeps a glow; Mertens
    adds a purple flare ring and robust SPD-MEF a hard orange halo (also in the team's
    visual QA).
  - **P1_294** (sea, trees) and **P1_78** (cemetery colonnade) look good from all three;
    their relatively low scores come from moving water and foliage and very bright skies.
    "Worst" on SICE is relative: these are also good showcases.

## 6. Moving objects

See [Moving objects](motion.html) for DeghostingIQA.

## 7. A metric property behind part of the static gap

MEF-SSIM, designed for static scenes, lowers its weighting exponent where the input
structures disagree, so its "desired" patch becomes a blend; a method that commits to one
exposure (as robust SPD-MEF does when it rejects) is penalised even where its choice looks
fine. Part of robust SPD-MEF's static deficit is this property, and the visible part is the
lost detail and false colour shown above (pipeline audit, section on the static
explanation).
