# Choosing a method from the inputs: motion test, then Mertens or robust SPD-MEF

Extension analysis for the talk (`scripts/method_choice.py`, inputs only, no fusion).
Motion score D: neighbouring exposures (sorted by brightness) are registered with SIFT +
RANSAC, the darker is histogram-matched to the brighter, and D is the share of pixels that
are well exposed (local mean 0.04–0.96) and textured (local sd > 0.02) in both whose 15 × 15
structure correlation is below 0.5; a scene takes its most dissimilar pair. Images are
reduced to a 768 px long side. Static and moving labels are the datasets' (MEFB, SICE
static; DeghostingIQA moving), so a flagged MEFB pair can still contain real motion.

## Detection

| Set | Moving caught | Static kept |
|---|---|---|
| 150 study scenes, cut refitted with each scene left out | 18/20 | 117/130 |
| 50 new two-exposure brackets, cut 0.0538 from the 150 | 14/20 | 30/30 |

Flagged as moving: MEFB 12/100, SICE 1/30, DeghostingIQA 18/20;
new: SICE pairs 0/30, DeghostingIQA cut to darkest + brightest 14/20.
Wrong calls (dataset, scene, D): mefb/flowerGate 0.269, mefb/road 0.185, mefb/town 0.239, mefb/Memorial 0.112, mefb/Ostrow 0.08, mefb/Venice 0.195, mefb/Exploratorium 0.257, mefb/ColorChecker 0.475, mefb/Igloo 0.35, mefb/Night 0.833, mefb/Sky 0.368, mefb/Window2 0.083, sice/P1_294 0.317, deghostingiqa/Llandudno 0.003, deghostingiqa/Russ1 0.012, deghostingiqa_two/Arch 0.002, deghostingiqa_two/Campus 0.048, deghostingiqa_two/Cliff 0.044, deghostingiqa_two/Llandudno 0.002, deghostingiqa_two/Russ1 0.013, deghostingiqa_two/YWFusionopolis 0.053.
Night, Sky and Venice are among the 8 MEFB pairs tagged by hand for possible motion
(Project Report/analysis/failures.md §4).

## Routing quality (leave-one-out decisions; study metric per dataset)

| Dataset | Always Mertens | Always baseline | Always robust | Routed |
|---|---|---|---|---|
| mefb | 0.9757 | 0.9770 | 0.9400 | 0.9618 |
| sice | 0.9861 | 0.9849 | 0.9802 | 0.9851 |
| deghostingiqa | 0.8286 | 0.8478 | 0.9632 | 0.9493 |

MEFB and SICE scored with MEF-SSIM (SICE: five exposures, common target), DeghostingIQA with
MEF-SSIMd. Static ties used on the slide: MEFB baseline − Mertens +0.0013, CI [−0.0007,
+0.0034] (Evaluation/static); SICE five exposures baseline − Mertens −0.0012, CI [−0.0029,
+0.0005], 13/17 (10,000 bootstrap resamples, seed 0, computed from Evaluation/exposure/case-scores.csv).

## Compute (authors' MATLAB code, median seconds per scene, explorer runs)

- deghostingiqa/mertens: 0.215 s
- deghostingiqa/spd_baseline: 6.124 s
- deghostingiqa/spd_robust: 6.258 s
- mefb/mertens: 0.068 s
- mefb/spd_baseline: 2.073 s
- mefb/spd_robust: 2.117 s
- sice/mertens: 0.297 s
- sice/spd_baseline: 6.911 s
- sice/spd_robust: 7.028 s

Our Python ports are not optimised for speed (SICE 1024 px: Mertens 2.72 s, baseline
1.72 s), so the method costs are taken from the authors' code; OpenCV's C++ Mertens takes
0.34 s there.
