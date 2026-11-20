# Choosing settings per image: can simple statistics do it?

Extension analysis. **Not a new fusion method**: a held-out test of whether a one-line
rule on cheap scene statistics picks better settings than the authors' fixed defaults.
Data: the focused full sweep (`scripts/explore.py run sweep-full`, 1,650 MATLAB jobs, all
150 scenes, authors' code, official metrics) and, to test the "two exposures = MEFB"
confound, 50 two-exposure brackets from outside MEFB (`sweep-two`, 400 jobs). Analysis: `scripts/adaptive.py sweep-full`
→ `results/explore/adaptive.json`.

## Method

- **Features** (all from the MATLAB runs, all cheap): number of exposures; mean brightness
  of the darkest and of the brightest exposure; their spread; the share of patches robust
  SPD-MEF rejects at default settings.
- **Policies**, compared by the gain in each scene's own metric (MEF-SSIM for MEFB and
  SICE, MEF-SSIMd for DeghostingIQA) over the default:
  - *best fixed*: the one setting with the highest mean gain on the training scenes;
  - *rule*: "if feature < cut use A, otherwise B", with feature, cut, A and B chosen on
    the training scenes;
  - *oracle*: each scene's best setting chosen with its own score (an upper bound no
    real policy can reach).
- **Leave one scene out**: for each of the 150 scenes, fit on the other 149, apply to
  it. Intervals: 95% percentile bootstrap over scenes.

## Results

**Robust SPD-MEF's structure threshold** (default 0.8; tried 0.5, 0.6, 0.7, 0.9)

| Policy | All 150 | MEFB (100) | SICE (30) | DeghostingIQA (20) | Scenes better / worse |
|---|---|---|---|---|---|
| Best fixed (0.5) | +0.0105 [+0.0066, +0.0150] | +0.0182 | +0.0032 | **−0.0176** | 118 / 29 |
| Rule | **+0.0120 [+0.0088, +0.0160]** | +0.0182 | 0.0000 | −0.0008 | 94 / 6 |
| Oracle | +0.0134 [+0.0102, +0.0173] | +0.0184 | +0.0033 | +0.0037 | 130 / 0 |

Rule fitted on all 150 scenes: **two exposures → threshold 0.5, otherwise the default
0.8.** (Each held-out fold fits its own rule on the other 149 scenes.)

- The single best fixed value is a bad deal for moving scenes: it gains on static pairs
  but gives back ghosts (−0.018 MEF-SSIMd on DeghostingIQA, worse on 18 of 20 scenes).
- The rule keeps almost all of the gain (90% of the oracle's) while leaving moving scenes
  essentially untouched (6 scenes worse overall, against 29 for the best fixed value).

**Mertens σ and exposure exponent** (small effects)

| Setting | Best fixed | Rule | Oracle | Rule chosen |
|---|---|---|---|---|
| σ (0.2; tried 0.15, 0.3, 0.4) | +0.0019 | +0.0018 | +0.0025 | ≤ 4 exposures → 0.4, else 0.3 |
| exposure exponent (1; tried 0, 0.5) | +0.0014 | +0.0020 | +0.0032 | ≤ 4 exposures → 0, else 0.5 |

Gains of about +0.002: real (intervals exclude zero) but invisible in the images.

## Breaking the "two exposures = MEFB" confound

In the three datasets, the 100 two-exposure scenes are exactly the 100 MEFB scenes, so the
rule above could be recognising the benchmark rather than the bracket. To separate the two,
50 new two-exposure brackets were made from scenes **outside MEFB** and run through the
same MATLAB code (`scripts/explore.py run sweep-two`, 400 jobs, none failed):

- **SICE, static (30):** each scene's own two-exposure set (darkest and brightest of its
  five), scored with MEF-SSIM.
- **DeghostingIQA, moving (20):** each scene cut to its darkest and brightest photo, still
  with moving people and objects, scored with MEF-SSIMd.

**Test 1: the rule fitted on the original 150 scenes, applied unchanged to the 50 new ones**
(both new sets have two exposures, so the rule picks 0.5 for all of them):

| New scenes | Gain of 0.5 over 0.8 | 95% CI | Better / worse | Best value per scene |
|---|---|---|---|---|
| SICE, two exposures, static (30) | **+0.043** | [+0.029, +0.059] | 28 / 2 | 0.5 on 27 of 30 |
| DeghostingIQA, two exposures, moving (20) | −0.003 | [−0.015, +0.008] | 12 / 8 | spread over every value |

- **The static gain is not an MEFB artefact.** On two-exposure SICE pairs the loose
  threshold helps even more than on MEFB (+0.043 against +0.018), and robust SPD-MEF's
  static misfire is there too: at the default it scores 0.923 against 0.985 for Mertens.
- **On two-photo brackets with motion the rule is not safe.** On average it neither helps
  nor hurts (the interval spans zero), but it makes 8 of 20 scenes worse. The worst,
  `Russ1`, loses 0.085 MEF-SSIMd, the size of a visible ghost, and `Brunswick`, `Cliff`,
  `Square` and `Arch` lose 0.02 to 0.03. With five photos the same threshold made 18 of 20
  moving scenes worse; with only the two extreme photos, the default already rejects about
  half the patches (median 53%), so loosening it recovers real detail in some scenes and
  lets ghosts through in others.

**Test 2: leave-one-out over all 200 scenes.** The search finds the same rule (two
exposures → 0.5, otherwise 0.8): held-out gain +0.0152 [+0.0110, +0.0199] against +0.0140 for
the best fixed value and +0.0175 for the oracle. Per dataset: MEFB +0.018, two-exposure SICE
+0.043, five-exposure SICE 0.000, moving five-exposure −0.001, moving two-exposure −0.003.

**No cheap feature here tells a moving two-photo bracket from a static one.** Robust
SPD-MEF's rejected share is about 50% for both (medians 53% and 57%), because with two
extreme exposures the structure test fires on exposure differences as much as on motion.
The brightness spread differs between the two sets (medians 0.50 and 0.81), but only
because the datasets bracket differently, which would be a new confound, and the
leave-one-out search does not choose it.

## What this does and does not show

- **Shows:** robust SPD-MEF's one consequential setting can be chosen per scene from the
  number of exposures for **static** scenes: loosening it for two-photo brackets helps on
  MEFB and, more, on SICE pairs outside MEFB, so the gain belongs to the bracket and not to
  the benchmark. With five photos the default keeps ghost removal intact. Mertens'
  defaults leave almost nothing to gain.
- **Caveat 1 (motion in two-photo brackets, tested):** for a two-photo bracket with motion
  the rule is a coin flip: no average harm, but 8 of 20 scenes worse, one by a visible
  margin. The number of exposures cannot know whether something moved, and none of the
  cheap features here can either. Use the rule only when the scene is known to be static;
  otherwise a direct motion measure is needed (e.g. the rejected share after exposure
  normalisation and registration, or a structure test between photos of similar
  brightness).
- **Caveat 2 (metric):** the gains are measured with the same metrics whose limits are
  described in Can we trust the metrics?; the static-pair gain partly reflects MEF-SSIM's
  preference for blends.
- **Caveat 3:** one setting at a time; interactions between settings are not explored.
