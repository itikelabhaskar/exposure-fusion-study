# Hyperparameters: how much do the settings matter?

Extension analysis (not in the proposal). Every fusion runs the authors' own MATLAB code
(`matlab/explore_batch.m`: `mertens_steps`, equal to their `exposure_fusion` at defaults,
and the instrumented, otherwise unchanged `spd_mef`); every score is the official MATLAB
metric on the RGB8 output (MEF-SSIM for MEFB and SICE, MEF-SSIMd for DeghostingIQA).
Jobs: `scripts/explore.py run sweep-quick` / `sweep-full`; summary
`results/explore/sweeps.json` / `sweep_full.json`. The charts below the text are drawn
from those files.

## Design

- **One setting at a time** around the authors' defaults, all others fixed.
- **Quick sweep**: 30 scenes chosen evenly from each dataset's manifest order before
  any result was seen (12 MEFB, 8 SICE five-exposure, 10 DeghostingIQA), 1,390 jobs.
- **Focused full sweep**: all 150 scenes, only the settings the quick sweep showed to
  matter or to trade off between datasets (robust SPD-MEF's structure threshold;
  Mertens' σ and exposure exponent), 1,650 jobs.
- Each value is compared with the default **on the same scenes**: mean paired difference,
  95% percentile bootstrap interval (2,000 resamples), wins/losses.
- Caveat: the score being optimised is the metric itself. A setting that raises MEF-SSIM
  is not automatically better looking (see Can we trust the metrics?).

## Quick sweep: what moves the score (paired difference to the default)

| Method · setting (default) | Value | MEFB (12) | SICE (8) | DeghostingIQA (10) |
|---|---|---|---|---|
| Mertens · pyramid levels (full) | 2 | −0.296 | −0.458 | −0.116 |
| | 4 | −0.152 | −0.116 | −0.019 |
| | 6 | −0.028 | −0.024 | −0.002 |
| Mertens · σ well-exposedness (0.2) | 0.1 | −0.0006 | −0.0013 | −0.0084 |
| | 0.4 | +0.0020 | −0.0015 | +0.0036 |
| Mertens · exposure exponent (1) | 0 | +0.0024 | −0.0060 | +0.0017 |
| | 2 | −0.0014 | −0.0005 | −0.0046 |
| Mertens · contrast exponent (1) | 0 | −0.0024 | −0.0007 | +0.0024 |
| SPD-MEF · local σl (0.5) | 0.2 | −0.065 (baseline) / −0.060 (robust) | −0.019 | −0.0057 |
| | 1.0 | +0.0040 | +0.0013 | −0.0002 |
| SPD-MEF · patch size (21) | 11 | −0.0096 (baseline) | −0.0077 | −0.0000 |
| | 31 | +0.0029 (baseline) | +0.0020 | −0.0030 |
| SPD-MEF · global σg (0.2) | 0.1 | −0.0137 (baseline) | +0.0016 | −0.0045 |
| SPD-MEF · strength exponent p (4) | 1 | −0.0032 (baseline) | −0.0017 | −0.0018 |
| Robust · structure threshold (0.8) | 0.6 | **+0.0102 (12/0)** | +0.0012 | **−0.0075 (2/8)** |
| | 0.9 | −0.0080 | −0.0016 | −0.0040 |
| Robust · brightness threshold (0.1) | 0.05 / 0.2 | −0.0007 / +0.0003 | ≈0 | ≈0 |

(Values are MEF-SSIM differences for MEFB/SICE and MEF-SSIMd differences for
DeghostingIQA. SPD-MEF rows: the MEFB and SICE columns are the baseline variant unless
marked, the DeghostingIQA column is the robust variant (the baseline is not swept on
moving scenes); robust and baseline differ by at most 0.0007 on SICE for these rows. The
two threshold rows exist only for the robust variant.)

## What this means

1. **The defaults are close to optimal.** Almost every single change moves the mean by
   less than ±0.003, often with intervals that include zero.
2. **Two settings are large effects, and the defaults are already right.** A shallow
   Mertens pyramid is catastrophic (−0.30 to −0.46 at two levels), matching the team's
   ablation; a narrow SPD-MEF local spread σl = 0.2 costs up to −0.065.
3. **Some best values depend on the data.** Dropping Mertens' exposure cue helps the
   two-exposure MEFB pairs (+0.0024) but hurts five-exposure SICE (−0.0060); a wider
   SPD-MEF patch helps static scenes and hurts dynamic ones.
4. **One genuine trade-off: robust SPD-MEF's structure threshold.** Loosening it to 0.6
   helps every one of the 12 static MEFB pairs (+0.010) because fewer good patches are
   rejected, and hurts 8 of 10 dynamic scenes (−0.0075) because some ghosts get through.
   No single value is best for both; this is what the per-image analysis
   (Choosing settings per image) tests.

## Focused full sweep (all 150 scenes)

Paired difference to the default, 95% bootstrap interval, scenes better/worse
(`results/explore/sweep_full.json`).

| Setting | Value | MEFB (100) | SICE (30) | DeghostingIQA (20) |
|---|---|---|---|---|
| Robust · structure threshold (0.8) | 0.5 | **+0.0182 [+0.0137, +0.0239] 94/5** | +0.0032 [+0.0010, +0.0064] 22/6 | **−0.0176 [−0.0237, −0.0119] 2/18** |
| | 0.6 | +0.0132, 94/5 | +0.0028, 22/6 | −0.0098, 3/17 |
| | 0.7 | +0.0064, 92/6 | +0.0018, 22/6 | −0.0033, 4/16 |
| | 0.9 | −0.0086, 6/92 | −0.0030, 1/29 | +0.0004, 6/14 |
| Mertens · σ (0.2) | 0.15 | −0.0012, 12/88 | −0.0006, 5/25 | −0.0037, 5/15 |
| | 0.3 | +0.0015, 94/6 | −0.0001, 10/20 | +0.0037, 14/6 |
| | 0.4 | +0.0021, 90/10 | −0.0010, 5/25 | +0.0048, 15/5 |
| Mertens · exposure exponent (1) | 0 | +0.0025, 81/19 | −0.0051, 1/29 | +0.0042 (CI spans 0), 13/7 |
| | 0.5 | +0.0013, 95/5 | +0.0000, 11/19 | +0.0034, 14/6 |

The quick sweep's picture holds on all 150 scenes:
- **The structure threshold is a clean static-versus-motion trade-off.** Loosening it from
  0.8 to 0.5 improves 94 of 100 static pairs (+0.018) because fewer good patches are
  replaced, and worsens 18 of 20 moving scenes (−0.018) because ghosts start to get
  through. Tightening it to 0.9 does the opposite on static data and gains nothing on
  motion. The default 0.8 is the right choice if one value must serve both.
- **Mertens' σ and exposure exponent** move scores by about ±0.002 to ±0.005, in opposite
  directions on two-exposure (MEFB) and five-exposure (SICE) data. Too small to see.
- Whether a cheap rule can pick the threshold per scene is tested in Choosing settings
  per image: "two exposures → 0.5, otherwise 0.8" keeps the static gain without giving
  up ghost removal on five-photo brackets. Tested on two-photo brackets outside MEFB, the
  static gain holds (+0.043 on 30 SICE pairs) but on two-photo brackets with motion the
  rule worsens 8 of 20 scenes, so it is only safe when the scene is known to be static.
