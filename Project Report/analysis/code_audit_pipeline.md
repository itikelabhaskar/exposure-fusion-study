# Evaluation-pipeline correctness audit

Audited tree: `main` at `957245b` (2026-11-30), read-only apart from this file.
Scope: metric bridge and MATLAB glue, data and resizing, perturbation and registration,
study runners, statistics and generated reports, and how far the metrics support the
claims made with them.

## How this audit was done, and what it could not do

- **Read:** every file listed in the brief; the official metric code, i.e. MEF-SSIMd at
  `external/MEF-SSIMd` (commit `7ee7ef69`) and MEFB's `metrics/` + `compute_metrics.m`.
  `MEIF-dev/external/MEFB/` is empty in this checkout (still downloading), so MEFB was
  read from the sibling checkout `../MEIF/external/MEFB`, which is at the pinned commit
  `9e185bf8`.
- **Papers:** Ma, Zeng & Wang 2015 (MEF-SSIM), Fang et al. 2020 (MEF-SSIMd),
  Zhang 2020 (MEFB preprint) and Cai, Gu & Zhang 2018 (SICE), read as extracted text.
- **Runs:**
  - `uv run pytest -q`: 219 passed, 4 skipped. The 4 skipped are the MATLAB/Octave bridge
    tests (`tests/test_metrics.py:23`).
  - Three scratch scripts (outside the repo): an independent recompute of the static
    statistics; static contrasts split by the input-only alignment screen; a coverage
    simulation of the D8 bootstrap.
- **Not possible here:**
  - MATLAB R2026b is installed, but `ver` lists only MATLAB and MATLAB Copilot. There is
    no Image Processing Toolbox (`exist('imhistmatch') = 0`, `exist('fspecial') = 0`)
    and no Octave, so the official metrics could not be executed.
  - `data/` is a broken symlink and `results/` holds only the dashboard, so no run could
    be rescored.
  - Evidence for metric-call correctness is therefore code reading plus the committed M4
    reproduction reports, and recomputation is limited to the committed
    `Evaluation/static/scores.csv`.

**Verdicts:**
- **Correct**: matches the paper or official code.
- **Deviation-documented**: differs, and the repo says so.
- **Deviation-undocumented**: differs, or a material caveat is missing from the reports.
- **Bug**: wrong behaviour.

**Severity:**
- **High**: would change a headline conclusion.
- **Medium**: changes the interpretation, or needs a stated caveat.
- **Low**: latent, or a small effect.
- **Trivial**: cosmetic.

## Summary

| # | Component | Verdict | Severity |
|---|---|---|---|
| 1 | MEF-SSIM call (inputs, grey, uint8, sizes, defaults) | Correct | - |
| 2 | MEF-SSIMd call (reorder, grey, defaults, reference sweep) | Correct | - |
| 3 | Bridge mechanics (jobs, workers, completeness, MATLAB-only rows) | Correct; one latent silent-resize path | Low |
| 4 | Scored image = saved RGB8 = diagnosed image | Correct | - |
| 5 | Exposure ordering | Correct (both metrics are order-invariant) | - |
| 6 | Resizing (D4) and decoding (D6) | Correct, consistent per dataset; kernels differ across datasets (documented) | - |
| 7 | Dynamic scoring inputs / published outputs | Correct; one undocumented asymmetry for 5 resized scenes | Low |
| 8 | Misalignment perturbation | Correct | - |
| 9 | Registration (ECC / SIFT, warp direction, endpoint error) | Correct code; the "0.2 px error" reading is misleading | Low |
| 10 | Misalignment arms and scoring | Correct; selection bias documented; latent K>2 evidence overwrite | Low |
| 11 | Exposure study design | Correct as defined; common target self-referential for the five-set | Low |
| 12 | Ablation | Correct; colour-cue effects invisible to a grey metric (undocumented) | Medium (with 17) |
| 13 | Diagnostics and PSNR/SSIM | Correct; deviation from the reference SSIM recipe documented | - |
| 14 | Subset selection / leakage | No leakage found; input-only and seeded | - |
| 15 | Static "aligned/no motion" framing vs alignment evidence | Deviation-undocumented | Medium |
| 16 | Statistics (D8) | Correct as specified; percentile CIs under-cover at n = 15-20 | Low |
| 17 | Metric-method shared construction (SPD-MEF authors) | Deviation-undocumented | Medium |
| 18 | Reports vs code | Static recomputed exactly; others internally consistent; cosmetic repr leak | Trivial |
| 19 | Provenance / resume | Correct; two latent weaknesses | Low |

No bug was found that changes any reported number. The open issues are about
interpretation: what the scores mean, and for which pairs (sections 15, 17, 20).

---

## 1. MEF-SSIM call

**What the official code expects.** MEFB `metrics/metricsMEF_SSIM.m:8-23`, called from
`compute_metrics.m:80-101` with raw `imread` output.
- Each colour input is converted with `rgb2gray` on uint8, so the grey image is
  rounded uint8.
- The fused image is used as `double(rgb2gray(fused))`.
- Then `mef_ms_ssim(imgSeq, fI)` runs with its defaults (`mef_ms_ssim.m:93-110`):
  - K = 0.03, so C = (0.03·255)²;
  - Gaussian 11×11 window, σ = 1.5;
  - 3 scales, weights [0.0448 0.2856 0.3001] normalised;
  - inputs in [0, 255] grey.
- It returns -Inf if `min(H,W)/4 < 11` (`mef_ms_ssim.m:119-127`).

**What ours does.** `matlab/mef_metrics_batch.m`:
- Inputs are read with `imread` and must be uint8 (`:79`). Single-channel inputs are
  replicated to 3 channels (`:78`), and each is converted with
  `rgb2gray(squeeze(colour(:,:,:,k)))` into a double stack (`:90`).
- The fused image is `double(rgb2gray(imread(fused)))` (`:46-48`), with a hard size check
  against the inputs (`:49-51`).
- `mef_ms_ssim(seq, fused)` runs with defaults (`:53`). `-Inf`/`NaN` become non-finite
  scores that `engine._valid_score` (`engine.py:226-230`) counts as failures, so they
  are never silently kept.
- Inputs and fused image are both 8-bit, in [0, 255] grey, at identical size and in
  identical orientation.

**Evidence.**
- Line-by-line equivalence with `metricsMEF_SSIM.m`. The only difference is K inputs
  instead of 2, which `mef_ms_ssim` supports natively.
- `Evaluation/m4/MEF_SSIM_CHECK.md`: all 2,100 stored MEFB values were reproduced through
  this exact bridge, with max |diff| < 5e-6 per method. This is consistent with MEFB
  having stored rounded values.

**Verdict:** Correct.

## 2. MEF-SSIMd call

**What the official code expects.**
- `demo.m:9-23`:
  - `uint8(load_images)`, then `uint8(reorderByLum(...))`;
  - `rgb2gray` per exposure and of the fused image;
  - `mef_ms_ssim_d(imgSeq, fI)` with its defaults (`mef_ms_ssim_d.m:62-87`: C = (0.03·255)²,
    p = 4, T = 0.5, Gaussian 11×11).
- Inside `mef_ssim_d.m`:
  - every exposure is swept as the reference (`:26`);
  - latent images are built with `imhistmatch(ref, other)` (`:35`);
  - static-region quality is computed once (`:63`, `refIdx==1`);
  - dynamic quality is the maximum over references (`:114`);
  - Q = (Qs + Qd)/2 (`:117`).

**What ours does.**
- `load_sequence(..., reorder=true)` applies `uint8(reorderByLum(colour))` to the uint8
  colour stack (`mef_metrics_batch.m:85-87`), then `rgb2gray`.
- `mef_ms_ssim_d(seq, fused)` runs with defaults (`:55`).
- No reference is imposed, so the official sweep is untouched. The SPD-MEF fusion
  reference is recorded separately (`studies/dynamic.py:205-208`) and plays no role in
  scoring.

**Evidence.**
- Code equivalence with `demo.m`.
- `Evaluation/m4/MEF_SSIMD_CHECK.md`: per-scene SRCC against MOS reproduces Fang et al.
  Table II within 0.001 on 18/20 scenes. Wroclav has one unreadable image; Brunswick
  differs by 0.833 vs 0.883, which is unexplained but disclosed. The dynamic study
  reproduces the same table through its own input path (`Evaluation/dynamic/REPORT.md`).
- The Octave path patches `strel('disk')` and uses an approximate `imhistmatch`. Its rows
  are labelled `approximate` (`bridge.py:220`), and `engine.row_matches` accepts only
  `runtime == "matlab"` (`engine.py:175-184`), so Octave numbers cannot reach a report.

**Verdict:** Correct.

## 3. Bridge mechanics (`Code/mef/metrics/bridge.py`)

- **Job transfer.**
  - Jobs go to MATLAB as CSV, and paths containing `,`, `|` or a newline are rejected
    (`:100-108`).
  - All study scene ids and paths were checked: none contains `__`, `--`, `,` or `|`.
    `engine.score_jobs` derives the case id with `split("__")` (`engine.py:295`), so this
    matters.
- **Workers and completion.**
  - `-singleCompThread` per worker (`:54`); workers are dealt jobs round-robin.
  - Completion is proven by a `.done` marker. A dead worker raises, and missing rows
    raise (`:201-214`). The result is re-indexed to the job order (`:221`).
- **Latent issue (Low).** `load_sequence` with no `resize` takes the first input's size
  and silently `imresize`s any other input that differs (`mef_metrics_batch.m:71-82`).
  - Studies never pass `resize` (`engine.py:304`), and `load_stack` enforces manifest
    shapes, so this cannot fire today.
  - But a geometry error (for example a mis-cropped input) would be resampled instead
    of rejected. Raising when `resize` is empty and sizes differ would be safer.
- **Doc drift (Trivial).** The docstring says Octave is the default runtime (`:8`, `:64`).
  True for the bridge, but the engine forces MATLAB (`engine.py:298`).

**Verdict:** Correct, plus one latent Low issue.

## 4. Which image is scored

- The engine writes the RGB8 PNG with `write_image`: clip, `rint(x·255)`, uint8,
  BGR→RGB (`io.py:44-58`). The metric job points at that same PNG
  (`engine.py:98-106`, `:129-139`; misalignment `studies/misalignment.py:141-148`).
- Diagnostics use `quantize(image)` (`methods.py:36-39`), the identical rounding
  formula, so they describe the scored pixels.
- SICE PSNR/SSIM also use `quantize` (`studies/exposure.py:83-87`).
- Fusion outputs are clipped to [0, 1] (`methods.py:29-33`), as D7 requires.
- Published DeghostingIQA images are scored from the distributed file itself.
  - Their diagnostics use OpenCV's decode (`studies/dynamic.py:173-181`). For JPEGs
    that may differ from MATLAB's decode by a few levels.
  - This affects diagnostics only; the scores come from MATLAB.

**Verdict:** Correct ("pixels scored = pixels fused = pixels diagnosed" holds).

## 5. Exposure ordering

- Manifests order exposures darkest first by mean Rec.601 luma
  (`scripts/build_manifests.py:41-57`). DeghostingIQA has five scenes whose file order
  differs, recorded in the manifest notes.
- **Neither metric depends on the order.**
  - MEF-SSIM: every quantity in `mef_ssim.m` (R, the weights, the desired patch) is a
    sum or maximum over k.
  - MEF-SSIMd:
    - the static/dynamic map is an AND over unordered pairs i<j
      (`generate_intermediate.m:59-86`);
    - the static score uses per-k sums;
    - the dynamic score is the maximum over a reference sweep that permutes covariantly.
- So `reorderByLum` (sum of RGB) disagreeing with our Rec.601 order on near-tied scenes
  cannot change a score. For example, NoiseCam has 10 exposures with mean luma
  0.141-0.147, and Llandudno has 0.3847 vs 0.3856.
- Order matters only for the fusion side: the SPD-MEF reference choice and the SICE
  rank-based selections. Both use the documented luma order.

**Verdict:** Correct (analytic; could not be executed without the toolbox).

## 6. Resizing and decoding (D4, D6)

**MEFB.**
- Native size, original files.
- OpenCV and MATLAB decodes were checked identical on all 200 inputs
  (`scripts/prepare_study_inputs.py:73-94`), so fusion and metric read the same pixels.

**SICE.**
- Each exposure, and the reference, passes through
  `load_stack(..., max_side=1024)` → `apply_policy` (INTER_AREA, never upscaled, clipped)
  → `write_image` PNG (`prepare_study_inputs.py:159-203`, `resize.py:78-98`).
- Fusion reads those PNGs via `sice_study.json`. The metric reads the same PNGs. The
  reference uses the same policy.
- Resizing is therefore applied identically to inputs, references and metric inputs;
  outputs are produced at that size and never resized.

**DeghostingIQA.**
- MATLAB `imread`, then `imresize` (bicubic, antialiased) to the published fused size,
  only for the 5 scenes whose published outputs were reduced. This is followed by a
  lossless metadata-free re-encode (`prepare_study_inputs.py:60-70`, `:113-156`;
  `matlab/export_decoded.m:13-24`).
- Fusion and metric both read these PNGs, and the published outputs are scored at their
  own geometry.

**Cross-dataset.** The kernels differ (INTER_AREA for SICE, MATLAB bicubic for
DeghostingIQA). This is documented as D4, and no comparison crosses datasets.

**Doc drift (Trivial).** `resize.py:8` still says "The cap itself is not decided yet".

**Verdict:** Correct.

## 7. Dynamic scoring (`studies/dynamic.py`)

- **Inputs.** Every exposure of the study manifest, for our outputs and for the 9
  published outputs alike (`:139`, `:187-188`). This is the official definition. The
  reference is swept by the metric, so the SPD-MEF reference choice (recorded, `:205-208`)
  is neither needed nor rewarded beyond what the max-over-references rule does.
- **Camera-motion audit** (`scripts/audit_camera_motion.py`):
  - SIFT finds at most 0.78 px global motion over all 64 exposure pairs
    (my tabulation of `Evaluation/manifests/dynamic_camera_audit.json`).
  - The large ECC values (up to 13.8 px on Readingman) are ECC being pulled by moving
    objects.
  - "No scene flagged" is therefore credible. Fang et al. state that the sequences are
    "perfectly aligned".
- **Asymmetry, undocumented (Low).**
  - On the 5 reduced scenes (Lady, Men, ProfJeonEigth, Readingman, YWFusionopolis),
    our methods fuse the *downsampled* inputs, while the database methods fused at full
    resolution and were downsampled afterwards.
  - Ranks against the database on those scenes compare two pipelines. The scoring
    itself is consistent.
- **Ranking.** Rank = 1 + the number of readable database outputs with a higher score
  (`Evaluation/analysis/analyze.py:775-782`). That gives 1-10 positions (1-9 for Wroclav,
  which has 8 readable outputs). It is fine as reported ("median rank among the
  database's methods").

**Verdict:** Correct, plus one Low undocumented asymmetry.

## 8. Misalignment perturbation (`Code/mef/align/perturb.py`)

**Transforms.**
- `transforms` builds original→perturbed 2×3 matrices (`:10-35`):
  - translation of `magnitude` px in a seeded random direction;
  - or rotation by ±`magnitude`° about ((w-1)/2, (h-1)/2);
  - the reference row is identity (`:22-23`), so the reference exposure is kept fixed.
- The control copies one exposure's matrix to all (`:32-34`).
- Within a seed, the direction is the same at every magnitude (common random numbers).
  This gives paired magnitude curves, but only 3 directions per scene. Acceptable; note
  it if direction effects are discussed.

**Warping.**
- `warp` uses `cv2.warpAffine` forward (no `WARP_INVERSE_MAP`), bilinear, reflect-101,
  and skips identity exactly (`:38-54`). Zero magnitude is therefore bit-exact, as tested
  in `tests/test_perturb.py:10-14`.
- Sub-pixel shifts are real bilinear resampling. They also low-pass the moved exposure,
  most strongly at half-pixel phases. The common-motion control arm exists to expose
  this, and the report says it is "a comparison, not a bound"
  (`Project Report/report/sections/misalignment.tex:53-55`).

**Borders.**
- The fused image and the clean inputs are both cropped by 24 px
  (`studies/misalignment.py:118-122`, `:140`).
- The largest displacement at a corner of the 15 scenes is 8.9 px (1° rotation on
  816×612; my calculation from manifest sizes), so reflected borders never reach the
  scored area.
- `support_ok` checks each correction against the margin (`:96-109`, `:211-212`);
  there were 0 violations.

**Verdict:** Correct.

## 9. Registration (`Code/mef/align/registration.py`)

**ECC.**
- `findTransformECC(template=reference, input=moving)` returns W with
  ref(x) ≈ moving(Wx).
- For moving = warp(orig, P), that gives W ≈ P. The code returns `inv(W)` (`:163`): a
  forward moving→reference matrix, which is what `warp` needs.
- Affine model, 80 iterations, eps 1e-5, Gaussian prefilter 5, identity initialisation,
  on histogram-equalised Rec.601 luma (`:83-98`, `:152-164`).
- Adequate for ≤4 px. Every case converged.

**SIFT.**
- Lowe ratio 0.75, at least 6 matches (`:172-177`).
- `estimateAffinePartial2D(src=moving, dst=reference)` with RANSAC, 2 px threshold,
  2,000 iterations, `cv2.setRNGSeed(seed)`, refine 10 (`:178-193`), giving a
  moving→reference forward matrix.
- Partial-affine (4 DOF) contains the injected rigid motions. ECC-affine (6 DOF) is
  over-parameterised but harmless here.

**Endpoint error.**
- Compares the estimate with `invertAffineTransform(P)` on a 5×5 grid inside the 24 px
  margin (`studies/misalignment.py:203-210`). Direction is consistent.
- `tests/test_registration.py:18-38` recovers known shifts and rotations to < 0.5 px.
  Those tests use photometrically identical images, never two exposures.

**Misleading reading (Low, undocumented).**
- The report says ECC and SIFT "recover the injected transforms to about 0.2 px"
  (`misalignment.tex:43-46`).
- At zero magnitude, ECC on the clean pair is deterministic and identical to the
  selection-time estimate. The mean of the 15 scenes' `intrinsic_px` in
  `Evaluation/manifests/misalignment_scenes.json` is 0.196 px, exactly the table's ECC-at-zero
  error (0.196).
- So the "error" is the shift ECC measures between the two clean exposures: either a
  real sub-pixel misalignment or a photometric bias of cross-exposure ECC, which cannot
  be told apart. It is not an error in recovering the injected transform.
- Relative to its own zero estimate, ECC recovers the injection almost exactly (the
  error is flat from 0 to 4 px).
- Related: ECC at zero scores *below* raw at zero (0.9715 vs 0.9726 for Mertens). The
  correction costs more, in resampling, than it gains.

**Verdict:** Correct code; the interpretation needs one sentence (Low).

## 10. Misalignment arms and scoring (`studies/misalignment.py`)

- **Arms.**
  - Raw: fuse the perturbed pair.
  - ECC / SIFT: correct the non-reference exposure, then fuse; registration is shared
    by all methods (`prepared` cache, `:124-132`).
  - Control: the same transform on both exposures; the output is warped back with the
    inverse (`:189-190`).
  - All are scored with MEF-SSIM against the *clean* pair, both sides cropped.
- A failed registration keeps identity and is still scored. There were none.
- **Zero conditions.** Raw and control are computed once; the registered arms run once
  per seed (`:35-48`). The analysis averages seeds within a scene, then across scenes,
  and drops a scene mean if any seed is missing (`analyze.py:519-530`).
- **Selection bias.** Scenes were eligible only if both registrations converge and agree
  on the clean pair (59/100). This favours registration, and the report says so
  ("These pairs were chosen because both registrations succeed on them",
  `misalignment.tex:51-52`). Documented.
- **Latent (Low).** In `_prepare`, `evidence` is overwritten for each non-reference
  exposure (`:192-217`). With K = 2 that is one exposure; with K > 2 only the last
  exposure's registration evidence would be kept.

**Verdict:** Correct; one latent Low issue.

## 11. Exposure study (`studies/exposure.py`, `scripts/select_sice_subset.py`)

- **Sets.**
  - Rank sets from `round(linspace(0, K-1, 5))`, with close = [mid-1, mid, mid+1]
    (`select_sice_subset.py:79-87`).
  - In the subset there are 16 scenes with K = 7, giving five = [0,2,3,4,6] and
    close = [2,3,4]; 11 with K = 9, giving [0,2,4,6,8] and [3,4,5]; and one each with
    K = 10, 18 and 19.
  - For K = 7, "close" equals the middle three of the five-set, i.e. [b,c,d].
  - NumPy's round-half-to-even keeps K = 7 mirror-symmetric, so dark [0,2,3] and
    bright [3,4,6] mirror each other.
  - Selections are checked against the stored sets (`exposure.py:24-36`).
- **Targets.**
  - "Common" is MEF-SSIM against the five-set (`:49`).
  - "Own" is MEF-SSIM against the run's own inputs, and is labelled as not comparable.
- **Self-reference (Low, partly documented).**
  - The five-set's common target *is* its own input set, while 2 and 3 exposures are
    scored against a superset.
  - MEF-SSIM's desired patch takes the maximum contrast over all target exposures, so
    any omitted exposure caps the score.
  - "3→5: +0.02" therefore measures distance to a ceiling defined by the five-set
    itself; it is a design consequence, not an independent measurement of diminishing
    returns.
  - The report states "the same target for every count", but not this asymmetry.
- **Reference metrics.** PSNR/SSIM are computed against the identically resized SICE
  reference. SICE's references were picked from 13 methods' outputs, including Mertens
  and SPD-MEF (Cai et al. III-C). This is documented everywhere it is used, and a
  ≥ 35 dB flag guards against near-copies (0 flagged).

**Verdict:** Correct as defined; one Low caveat.

## 12. Ablation (`studies/ablation.py`)

- **Grid.** Deduplicated as stated (`:119-131`). Each output is scored against its own
  inputs; the highlight measure uses the quantised image.
- **Undocumented caveat (Medium, see 17).**
  - MEF-SSIM converts inputs and output to grey, so a saturation cue can only show up
    through its luminance side effects.
  - "Dropping any one measure changes MEF-SSIM by at most about 0.002"
    (`studies.tex:118`) is partly a property of the metric, not only of the cues.
  - The saturation cue's main effect, colour, is unmeasured.

**Verdict:** Correct code; the caveat is missing.

## 13. Diagnostics and reference metrics

- `diagnostics.py` uses Rec.601 luma (0.2989/0.5870/0.1140, close to MATLAB's
  `rgb2gray`), a 3×3 Laplacian variance, 7×7 local contrast and near-black/white
  percentages. These are descriptive only, never used to rank. Correct.
- `reference.py`:
  - PSNR on RGB with data range 1;
  - SSIM on luma with a Gaussian σ = 1.5 window (11×11 via scikit-image's truncation),
    K1/K2 0.01/0.03, population covariance.
  - Unlike Wang et al.'s published `ssim.m` recipe, there is no automatic downsampling.
    This is the documented D1 amendment ("fixed Python definitions").

**Verdict:** Correct / Deviation-documented.

## 14. Data selection and leakage

- No learned component, so "leakage" here means selection informed by results.
- Every selection is input-only and seeded, and committed before its study:
  - SICE subset (`select_sice_subset.py:9-28`, criteria changed 2026-11-08 before any
    fusion, documented);
  - misalignment scenes (`select_misalignment_scenes.py:33-52`);
  - ablation scenes (`Evaluation/manifests/ablation_scenes.json`, seeds 1702/1703);
  - crops (`Code/mef/data/crops.py`, `scripts/select_study_crops.py`, which read inputs
    only);
  - the camera audit.
- `engine.run` refuses a dirty tree. The run directory and `check_provenance.py` tie
  every run to the committed config and manifests.
- Results-based choices exist only in the galleries ("lowest", "largest disagreement"),
  which are evidence displays, not inputs to statistics.
- SICE eligibility (bracket covers the scene; ends genuinely under- and over-exposed)
  biases toward well-bracketed scenes. This is a generalisation limit, not leakage.

**Verdict:** Correct.

## 15. Static study: "aligned static scenes" vs the repo's own alignment evidence

**What the report says.**
- `validation_static.tex:83-92` explains robust SPD-MEF's static loss as the consistency
  test "discarding real detail" because there are "only two very different exposures",
  paying "for motion protection even when there is no motion".
- The conclusions say "On aligned static scenes no difference between the two was
  detected" (`closing.tex:107-108`).

**What the repo's own input-only evidence shows.** The misalignment selection screen
(`Evaluation/manifests/misalignment_scenes.json`) gives:
- 41 of the 100 MEFB pairs fail the alignment screen;
- in 13, ECC and SIFT *agree* (≤ 0.5 px) on more than 0.5 px of misalignment, including
  `building` (3.45 px, agreement 0.35) and `road` (2.31 px, agreement 0.40).

Joined with `Evaluation/static/scores.csv` (my scratch check):

| Pairs | n | robust - baseline | robust - Mertens | baseline - Mertens |
|---|---|---|---|---|
| all | 100 | -0.0371 | -0.0357 | +0.0013 |
| passed alignment screen | 59 | -0.0237 | -0.0219 | +0.0018 |
| failed screen | 41 | -0.0563 | -0.0556 | +0.0007 |
| ECC & SIFT agree on > 0.5 px | 13 | -0.0613 | -0.0625 | -0.0012 |

- The 8 pairs where robust loses most to the baseline all failed the screen. The worst
  two, road (-0.269) and building (-0.238), are the pairs the report uses to illustrate
  the mechanism (0.35 % and 2.8 % acceptance). Both have 2-3.5 px of camera
  misalignment that two independent estimators agree on.
- MEF-SSIM is a static-scene metric. Where input structures disagree it lowers the
  weighting exponent (p = tan(πR/2)), so its desired patch tends toward a *blend* of the
  inconsistent structures. That rewards ghosting-like averaging and penalises a
  deghosting method that commits to one exposure (Fang et al. 2020's motivation for
  MEF-SSIMd).
- Part of robust SPD-MEF's static deficit is therefore misalignment in nominally static
  pairs plus this metric property, not "no motion".

**What still holds.** The qualitative result survives:
- robust is still lower on the 59 screened pairs (-0.022);
- the primary baseline-vs-Mertens null is unchanged (+0.0018 on screened pairs).

**What is wrong.** The explanation and the word "aligned" are not supported for about a
fifth to two-fifths of the pairs.

**Verdict:** Deviation-undocumented, Medium. Suggested fix: report the screened-subset
contrasts alongside, and reword the mechanism to "inconsistency, from two very different
exposures *or* residual misalignment".

## 16. Statistics (D8; `Evaluation/analysis/analyze.py:108-150`)

**What is implemented.**
- Per-scene paired differences; mean and sample SD (ddof 1).
- Wilcoxon signed-rank, two-sided, with zero differences dropped (scipy's default
  `wilcox` handling).
- Bootstrap 95% CI: 10,000 resamples, seed 0, percentile.
- Win/tie/loss with ties at |Δ| < 1e-4.
- Seeds are averaged within a scene first.
- Missing units are counted, never imputed.
- No multiplicity correction; p-values are described as descriptive in PLAN D8 and in
  the report limitations.
- Units are MEF-SSIM differences (unitless) and dB for PSNR.

All of this matches PLAN D8 exactly.

**Bootstrap coverage (Low).** A percentile bootstrap of a mean under-covers at the
sample sizes used here. My simulation (2,000 replicates × 2,000 resamples):

| n | normal | lognormal |
|---|---|---|
| 15 | 0.913 | 0.815 |
| 20 | 0.922 | 0.873 |
| 30 | 0.929 | 0.883 |
| 100 | 0.950 | 0.922 |

- The misalignment contrasts have n = 15 and the dynamic contrasts n = 20, and several
  of those differences are skewed (for example robust − Mertens at raw 4 px, SD 0.134).
- No headline changes. The borderline intervals are the robust "ECC 4 px − clean"
  ([-0.0045, +0.0001]) and "SIFT 4 px − clean" ([-0.0043, +0.0003]). Read them as about
  90% intervals, or add a t or BCa interval as a check.
- On the static data, the percentile and t intervals agree to 1e-4 (n = 100).

**Verdict:** Correct as specified; Low caveat.

## 17. Metric and method share their construction (undocumented)

**MEF-SSIM.**
- MEF-SSIM (Ma, Zeng & Wang 2015) builds its desired patch exactly as SPD-MEF (Ma et
  al. 2017, the same first author) fuses:
  - contrast = maximum over exposures;
  - structure = a power-weighted average of the unit structure vectors;
  - luminance excluded from the score (Ma 2015, eq. 9 and the text after it).
- Baseline SPD-MEF thus places near MEF-SSIM's structural optimum by construction. That
  makes the static primary null (baseline ≈ Mertens) conservative for Mertens: fine.
  It also means any SPD advantage under MEF-SSIM is partly by construction.

**MEF-SSIMd.**
- MEF-SSIMd (Fang, Zhu, **Ma**, Wang, Li 2020) is closer still to *robust* SPD-MEF:
  - fixed p = 4 (`mef_ms_ssim_d.m:63`), the same as SPD-MEF's default `p=4.0`
    (`Code/mef/fusion/spd_mef.py:121`);
  - in dynamic regions, a reference built from one exposure plus `imhistmatch`
    latent images (`mef_ssim_d.m:32-40`), which is what robust SPD-MEF substitutes for
    inconsistent patches;
  - the maximum over every possible reference, so a method that commits to *any* single
    reference is rewarded.
- Robust SPD-MEF's 0.963 against Mertens' 0.829 is consistent with MOS (Fang et al.'s
  subjects also ranked SPD-MEF first), but the *size* of the gap is inflated by this
  shared construction.

**Missing from the report.** Neither point appears in the report or REPORT.md files.
Together with the grey-only issue below, this is the most important missing caveat.

**Verdict:** Deviation-undocumented, Medium.

## 18. Reported numbers vs code

- **Static.** Recomputed independently from the committed `Evaluation/static/scores.csv`:
  - every per-method mean and SD, every contrast's mean diff, SD diff, percentile CI
    (seed 0) and W/T/L, and the Wilcoxon p-values (0.447; robust − Mertens 1.1e-12;
    robust − baseline 7.7e-18) match `Evaluation/static/REPORT.md` and `numbers.json`
    exactly.
- **Other studies.** No raw runs are available.
  - Their REPORT tables agree with `Evaluation/analysis/numbers.json`, from which the LaTeX
    report reads; both are written by the same analysis run.
  - The misalignment table, contrasts and registration means are mutually consistent.
  - Dynamic SRCC 0.7362 equals M4.
  - `scripts/check_provenance.py` ties each report to a clean, complete run, but it does
    not recompute statistics from scores.
- **Cosmetic (Trivial).** The misalignment report prints numpy reprs:
  `{'ecc': np.int64(0), ...}` (`analyze.py:677-679`).

**Verdict:** Correct (static verified); Trivial cosmetic defect.

## 19. Provenance and resume (`engine.py`)

- **Correct.**
  - A dirty tree is refused.
  - The result fingerprint comes from the committed trees of the result-affecting paths.
  - Score rows must match case, target, metric and `runtime == matlab`.
  - Counts come from the task graph.
- **Latent (Low).**
  - (a) `_valid_record` accepts a published-file case without re-hashing it
    (`:195-197`). The manifest hash is checked only by `verify_data.py`, whose defaults
    exclude the derived study manifests (`scripts/verify_data.py:14`). The published
    paths are shared with `deghostingiqa.json`, so they are covered in practice.
  - (b) `latest_run` picks the complete run with the newest `summary.json` mtime
    (`analyze.py:76-84`), and `--summarise-only` rewrites `summary.json`. Re-summarising
    an older run can therefore silently switch which run the reports use.
    `check_provenance.py` would still validate whichever run is cited.

**Verdict:** Correct; two Low latent issues.

---

## 20. Can we trust the metrics?

**Implementation fidelity: yes, high confidence.**
- MEF-SSIM is called exactly as MEFB calls it, and reproduces 2,100 stored values to
  5e-6.
- MEF-SSIMd is called exactly as the authors' demo calls it, and reproduces the
  per-scene SRCC on 18/20 scenes to 0.001. The remaining two are disclosed.
- The scored pixels are the saved RGB8 pixels, at matching geometry, in the correct
  range and type. Exposure order cannot matter to either metric.

**Validity for the claims: partial.** The scores are faithful to the official
definitions; whether those definitions support each claim varies:

| Claim | Supported? | Why |
|---|---|---|
| Static: baseline ≈ Mertens (CI spans 0) | Yes, as a null | Differences of about 0.001 MEF-SSIM; the statement "not detected, not equivalence" is correctly worded. Note the construction bias toward SPD (17). |
| Static: robust well below | Direction yes, magnitude no | Inflated by misaligned "static" pairs and by MEF-SSIM's blend-favouring behaviour (15). |
| Static context: both above MEFB's 21 stored | Context only | Stated as uncontrolled (JPEG, unknown settings). Several learned entries were trained with MEF-SSIM as a loss (MEFB preprint), so MEF-SSIM is not a neutral judge for them. |
| Misalignment: drop, and registration recovery | Yes | MEF-SSIM against the clean pair is a well-posed comparison. The "0.2 px registration error" wording needs fixing (9). |
| Dynamic: robust >> Mertens | Direction yes (MOS also ranks SPD-MEF first) | The gap size is not perceptually calibrated (17, and the blind spots below). |
| Exposure: 2→3 large, 3→5 small | Yes, qualitatively | The 3→5 step is measured against the five-set's own ceiling (11). |
| Ablation: cues matter little | Only for luminance structure | Colour effects are invisible to the metric (12). |

**Known blind spots, from the papers and the code.**

*MEF-SSIM (Ma et al. 2015).*
- **Luminance only.** Colour is converted to grey (`rgb2gray`), and the authors list
  colour as future work. Robust SPD-MEF's false colour and speckle, catalogued in
  `closing.tex:41-45`, are invisible to the score.
- **No luminance term.** Absolute brightness is not scored, only relative luminance at
  coarser scales. A flatter or washed-out output can score higher; the report notes this
  (`closing.tex:60-61`).
- **Narrow validation set.**
  - 17 "nearly static" sequences, each with at least 3 exposures, and 8 pre-2013
    algorithms.
  - Never validated on two-exposure extreme pairs (all of MEFB), on misaligned pairs, or
    on learned methods.
  - Correlation was assessed within an image set, so averaging scores across scenes is
    not itself validated.
- **Designed for static scenes.** Inconsistent structures lower p, which favours blends
  and hence ghosts (Fang et al. 2020, Sec. I).
- **Optimisable.** It has been used directly as an optimisation target (MEF-Opt;
  MEF-SSIM-trained networks), so a high score can be bought without better images.
- MEFB's own advice is to evaluate with several kinds of metric, since rankings vary
  strongly from metric to metric.

*MEF-SSIMd (Fang et al. 2020).*
- **Inherits MEF-SSIM's grey, structure-only design.** It is single-scale: the official
  code calls `mef_ssim_d` once, despite the "ms" in the function name. It therefore
  lacks MEF-SSIM's coarse-scale luminance-consistency term, and does not reduce exactly
  to MEF-SSIM on static scenes, as the paper claims.
- **Q = (Qs + Qd)/2 regardless of region size** (`mef_ssim_d.m:117`, matching the paper's
  Fig. 8 example). A small moving region gets half the weight, which amplifies the
  ghosting differences behind the dynamic gap.
- **Assumes a pre-aligned sequence.** The paper registers with SIFT first; the code and
  this study do not. The database is described as perfectly aligned, and the audit
  supports this.
- **Segmentation is sensitive** to the threshold T = 0.5. A large T makes static-region
  quality depend on histogram-matching quality, which degrades where the reference
  exposure is saturated.
- **Max over references**: omitting a moving object is not penalised if that omission
  agrees with *some* exposure. `closing.tex:47-49` reports exactly this case for robust
  SPD-MEF.
- **Known failures.** "Nearly all models fail" on Arch and Office. Office is among
  robust SPD-MEF's four worst scenes here.
- **Weak validation in absolute terms.**
  - Mean per-scene SRCC is about 0.73 with 9 methods per scene, so for a pair of methods
    in one scene it agrees with humans only around 80% of the time.
  - Pooled over all 179 images, SRCC is 0.54 (`Evaluation/m4/MEF_SSIMD_CHECK.md`).
  - Score levels are therefore not comparable across scenes. Only the paired, per-scene
    contrasts used here are meaningful.
- **Shared construction** with SPD-MEF, both authored by Ma (17).

*SICE references (Cai et al. 2018).* They are the subjects' pick among 13 methods,
including Mertens and SPD-MEF, so PSNR/SSIM measure agreement with that pick. This is
documented.

**Bottom line.** The numbers are computed correctly and can be quoted as MEF-SSIM and
MEF-SSIMd values. Read them as rankings within a scene under grey-structure metrics built
by the SPD-MEF authors, not as perceptual magnitudes. The two places where the current
wording over-reaches are:
- the static explanation of robust SPD-MEF's loss (15);
- the absence of the metric-method construction caveat (17).

---

## 21. Prioritised findings

### Confirmed bugs

None that changes a reported number. The confirmed defects are latent or cosmetic:

1. **Low.** `matlab/mef_metrics_batch.m:71-82` silently resizes any input whose size
   differs from the first input's when no resize is requested. Make it an error unless
   `resize` is given.
2. **Low.** `studies/misalignment.py:192-217` keeps registration evidence only for the
   last non-reference exposure. This is harmless for K = 2 and wrong for K > 2.
3. **Low.** `Evaluation/analysis/analyze.py:76-84` selects the run by `summary.json` mtime,
   which `--summarise-only` rewrites.
4. **Low.** `engine._valid_record` (`:195-197`) never re-hashes published outputs, and
   `scripts/verify_data.py:14` does not include the derived study manifests by default.
5. **Trivial.** numpy reprs in `Evaluation/misalignment/REPORT.md` (`analyze.py:677-679`).
   Stale docstrings: `Code/mef/data/resize.py:8`, and `bridge.py:8` (default runtime).

### Suspected or interpretive issues, highest first

1. **Medium.** The static robust-SPD explanation and the word "aligned" contradict the
   repo's own alignment screen. The 8 worst robust − baseline pairs all failed it; road
   and building have 2-3.5 px of misalignment agreed by ECC and SIFT (15). Fix: report
   the screened-59 contrasts and reword.
2. **Medium.** The shared construction of MEF-SSIM/MEF-SSIMd with SPD-MEF (same author;
   p = 4; histogram-matched single-reference latent images; max over references) is not
   disclosed (17). Fix: add it to Limitations and to the dynamic discussion; present
   the 0.13 gap as a ranking, not a magnitude.
3. **Medium.** Both metrics are grey-only. Colour artefacts and the saturation-cue
   ablation are unmeasured (12, 20). Fix: add a Limitations bullet; qualify the cue
   ablation sentence.
4. **Low-Medium.** MEF-SSIMd's equal Qs/Qd weighting, single scale, and weak
   cross-scene validity (pooled SRCC 0.54) (20). Fix: avoid reading the across-scene
   means as quality levels.
5. **Low.** The "registration error ≈ 0.2 px" is the clean-pair intrinsic estimate
   (0.196 px), not an error in recovering the injection (9). Fix: one sentence.
6. **Low.** Percentile-bootstrap CIs under-cover at n = 15-20 (about 91% normal, 82-87%
   skewed) (16). Only the two borderline robust "registered − clean" intervals, which
   just touch 0, are sensitive to this. Fix: add a t or BCa check, or say "about 90%".
7. **Low.** The exposure study's common target is the five-set's own input set, so
   3→5 is measured against a ceiling defined by the five-set (11).
8. **Low.** DeghostingIQA's 5 reduced scenes: ours are fused at reduced size, theirs
   were fused at full size and then reduced. Ranks on those scenes compare two
   pipelines (7).
9. **Note.** The registration tests never use differently exposed images, and the
   metric-bridge tests are skipped on this machine. Metric correctness rests on the
   committed M4 reproductions, which are strong but not re-executable here until the
   Image Processing Toolbox is installed.
