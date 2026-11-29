# Experimental protocol

The submitted proposal defines CO1 through CO8. The following study definitions establish the comparisons, geometry, scoring and acceptance criteria.

## 1. Settled decisions

Each decision is fixed before the result it governs exists. Changing one later needs a
new protocol version, and both versions get reported.

| ID | Decision | Reason |
|---|---|---|
| D1 | MATLAB scores every reported fusion-quality metric (MEF-SSIM, MEF-SSIMd). Octave is a development check only. Amended 2026-11-12, before any exposure result: the supplementary PSNR and SSIM against SICE references use the data owner's fixed Python definitions (`mef.metrics.reference`, scikit-image 0.26), named in the report. | Official code is exact in MATLAB; Octave's MEF-SSIMd is approximate. |
| D2 | Misalignment: translations {0, 0.25, 0.5, 1, 2, 4} px; rotations {0, 0.1, 0.25, 0.5, 1}°; seeds 1701–1703; registration by ECC affine on equalised luminance and SIFT partial-affine (RANSAC); fixed scoring margin 24 px. | PLAN v1 recommendation; the pilot chose equalised preprocessing before fusion. |
| D3 | SICE: the data owner's 30-scene subset (`manifests/sice_subset.json`, seeded, K ≥ 7, alignment screen, extremes covered). All 30 are used (≥ 20 promised). | Fixed before any output. K ≥ 7 is a candidate filter; each scene is checked from its inputs (P1). |
| D4 | Resolution follows each dataset's convention: **MEFB at native size** (≤ 1200 px, the benchmark's own scale, so stored scores stay comparable); **DeghostingIQA at the database's own fused geometry** (5 scenes reduced to 1024 px by MATLAB bicubic, the path validated in M4); **SICE capped at a 1024 px long side** (area resampling, never upscaled, applied identically to inputs, references and metric inputs). | Removes the 1 px and interpolation mismatches the review found; SICE at 6000×4000 is intractable for the official metric. |
| D5 | Static data: baseline SPD-MEF is primary; robust is reported alongside. Dynamic data: robust SPD-MEF is the method under test; baseline is a labelled extra. | Like-for-like on static data; robust is designed for motion. |
| D6 | Pixels scored = pixels fused. When a study resizes, the resized inputs are written once as RGB8 PNG; fusion reads those files and the metric scores against the same files. MEFB native inputs are read from the original files by both. P1 checks that OpenCV and MATLAB decode them identically. | No hidden decoder or resampling difference between a method and its score. |
| D7 | Fused outputs are clipped to [0, 1] and saved as RGB8 PNG for scoring. Raw float arrays are kept only for P3's implementation-agreement checks. | Official metrics read 8-bit images. |
| D8 | Statistics, the same for every study: per-scene paired differences; mean ± sample SD (ddof 1); Wilcoxon signed-rank (two-sided); bootstrap 95% CI of the mean paired difference (10,000 resamples, seed 0, percentile); a tie is \|Δ\| < 1e-4. No multiplicity correction; p-values are descriptive. Seeds are averaged within a scene before averaging across scenes. Every table reports expected / attempted / valid / failed counts. Failures are never imputed or dropped. | Review findings 19 and 31. |
| D9 | Diagnostics: the data owner's definitions (`mef.metrics.diagnostics`: Rec.601 luma, Laplacian variance, 7×7 local contrast, near-black ≤ 0.02 and near-white ≥ 0.98 %), on the scored RGB8 output, whole image and per crop. They never rank methods. P8 adds the earlier depth observation's measure (share of pixels with mean RGB ≥ 0.98 in the highlight crop) under its own name. | Review finding 20. |
| D10 | Timing: ordinary study runs record a single call (`single_call_seconds`, fusion only, no I/O). Speed comparisons come only from P8's warm, repeated benchmark. | Review finding 35. |

## 2. Verification applied at every gate

The checks used depend on what exists by that phase (see each phase).
- **Tests:** `uv run pytest -q`, `ruff check`, `ruff format --check`, layering.
- **Recompute:** at least two reported numbers recomputed from raw outputs by a separate
  code path.
- **Cross-implementation:** ours vs the authors' code vs OpenCV, with fixed thresholds
  (P3).
- **Controls:**
  - identical inputs score 1;
  - zero perturbation equals the clean result;
  - known transforms are recovered;
  - a stored MEFB score is reproduced through the runner.
- **Visual:**
  - contact sheets and fixed crops are generated for every run;
  - a deterministic sample (stated per phase), plus every failure and every extreme value,
    is opened and inspected as images;
  - observations go into the phase report.
- **Provenance (from P2):** `scripts/check_provenance.py` confirms that every number in a
  report traces to a run directory with commit, clean flag, config, manifest, input and
  output hashes, MATLAB version and parameters.
- **Order:** the study definition (config + protocol section) is committed before its
  first run.

## 3. Phases and acceptance

Each phase lists its acceptance tests. *Met* means every test passes. *Partial* means a
named shortfall with evidence. A shortfall is never rounded up.

### P1 — Integrate and reconcile (no results)

- Data moved into the owner's layout without redownloading. All four archives
  re-verified against their pins and extracted with per-file inventories; every
  manifest file hash verified.
- Measure seeded perturbations and registration against the known transform.
- **Loader:** streams each exposure through the resize policy before stacking, and can
  load a subset of exposures. Peak memory is checked on the largest SICE scene.
- **Bridge:**
  - worker start-up inside the cleanup guard;
  - MATLAB single computational thread;
  - persistent per-run logs;
  - incremental, resumable scoring (rows are kept as they finish, and finished job IDs
    are skipped on rerun).
- **Crops:**
  - edge/halo crops for every dataset (input-only: the 128 px window with the largest
    luma gradient across the boundary between a dark and a bright region of the middle
    exposure);
  - moving-boundary crops for DeghostingIQA (largest histogram-matched difference to the
    reference exposure, clipped pixels excluded);
  - all crops rendered for visual confirmation; all 20 moving-boundary crops checked by
    eye.
- **SICE scenes:** the 30 checked from inputs (distinct exposure hashes, the owner's
  alignment screen, dimensions); the archive-vs-paper count difference (4,800 entries and
  K up to 28, vs 4,413 and 3–18) recorded as a deviation.
- **Corrections recorded:**
  - Table II prints 0.730 (column mean 0.7316). The 0.750 in the data owner's notes is a
    misreading.
  - The MEFB PDF is the 16-algorithm 2020 preprint; the 21 methods come from the pinned
    toolkit.
  - The published SICE journal copy is kept; the author manuscript is archived.
  - The earlier run's false "stored MEFB scores do not match" claim is retracted.
- `study documentation` reconciled into one current snapshot.

**Accept when:** tests and lint pass, 100% of manifest files verify, the crop sheets
have been inspected, and `study documentation` matches the tree.

### P2 — Runner, provenance, dashboard

- **`mef.experiments`:**
  - TOML config → `results/<study>/<run_id>/`;
  - per-case fused PNG plus a JSON record;
  - `scores.csv`, `diagnostics.csv`, `provenance.json`, contact sheets;
  - `--resume <run_dir>` reuses only artefacts whose config, manifest and code hashes
    match;
  - refuses a dirty tree for real studies;
  - MATLAB forced; at most 8 metric workers and 6 fusion processes.
- **Backends:**
  - Mertens and SPD-MEF (baseline, robust) in Python;
  - OpenCV `MergeMertens`;
  - the authors' MATLAB code (Mertens; SPD-MEF robust, and baseline via the instrumented
    gate-off copy), used for P3 and as the proposal's fallback.
- `scripts/reproduce_all.py`: one command, with `--plan` listing every job; every study
  registers itself; `--resume` works.
- `scripts/check_provenance.py` and `scripts/build_dashboard.py`.
  - The dashboard is offline HTML in `results/dashboard/`. It reads
    `Evaluation/project/status.json`, a versioned schema with states not-started /
    in-progress / blocked / partial / pass / fail, and gate links.
  - Pages: overview, plan tracker, runs, one page per study (with side-by-side images and
    1:1 crops), visual QA.
  - Stale or missing evidence can never display "pass".
- A short measured pilot (4 MEFB pairs, 1 SICE scene) at 1, 4 and 8 workers fixes
  concurrency from peak memory and throughput.

**Accept when:**
- a synthetic end-to-end run works;
- a 2-pair real run reproduces MEFB's stored `SPD_MEF` MEF-SSIM within 5e-5;
- identical inputs score 1;
- an interrupted run resumes to identical output hashes;
- the dashboard opens offline with no broken links (checked by script).

### P3 — CO2: validation on all 100 MEFB pairs (native)

1. **Decoding:** OpenCV vs MATLAB decode of all 200 inputs (byte equality).
2. **Mertens, author profile vs the authors' MATLAB:** raw unclipped float. Per pair,
   PSNR (data range 1) and max absolute difference. Target ≥ 40 dB on every pair. Worst
   pairs get intermediate checks (weights, pyramid levels).
3. **Mertens vs OpenCV `MergeMertens`:**
   - OpenCV-convention profile, exponents (1,1,1) passed explicitly: target ≥ 40 dB on
     every pair;
   - "as shipped" defaults (OpenCV default exposure weight 0, one more pyramid level),
     reported with no threshold and with the known differences listed.
4. **SPD-MEF ours vs the authors' MATLAB,** baseline and robust: target ≥ 40 dB on every
   pair.
   - **Parity is decided per variant:** all 100 pairs ≥ 40 dB means parity.
   - Otherwise the variant is reported as a **partial port**, and the authors' code
     generates that variant's outputs in every later study (proposal Scope Limits). Port
     outputs remain as a labelled series.
5. **SPD-MEF vs MEFB's precomputed `SPD_MEF` images** (53 are JPEG, so agreement is
   lossy-limited):
   - per-pair PSNR for each tested profile;
   - "consistent with profile X" only if X is closer on ≥ 90 pairs with a median margin
     ≥ 1 dB;
   - the historical settings remain unknown either way.

**Accept when:** all five comparisons are reported for 100/100 pairs, each failed pair
has a disposition, and the parity/fallback decision is recorded.

### P4 — CO3: static comparison, all 100 MEFB pairs

- **Methods and scoring:** Mertens, SPD baseline (primary) and SPD robust. MEF-SSIM;
  diagnostics; single-call time.
- **Contrasts:** baseline − Mertens (primary); robust − Mertens; robust − baseline.
- **Context:** the 21 published methods' stored MEF-SSIM (native, verified in M0)
  alongside a new Mertens row.
  - Each method is labelled learned or classical, with its archived encoding.
  - Context is never mixed into the controlled comparison.
- **Visual:** all-pair contact sheets, galleries for each crop kind, and failure cases
  (the 5 lowest scores per method and the 5 largest disagreements).

**Accept when:** 300/300 cases are scored or have recorded failures, and the statistics
and galleries exist.

### P5 — CO5: misalignment, ≥ 15 MEFB scenes

- **Eligibility (input-only):** equalised ECC and SIFT both converge on the clean pair,
  agree within 0.5 px, and estimate intrinsic misalignment ≤ 0.5 px. The minimum side
  must be ≥ 2 × 24 + 128 px.
  - 15 scenes are drawn with seed 1701 from the eligible pairs, plus 3 ordered reserves.
  - A reserve replaces a scene only for invalid input data, never for a method or
    registration failure.
- **Reference and arms:**
  - The reference is exposure 1 (of 0–1). The other exposure is perturbed.
  - Arms: raw; ECC; SIFT; and the common-motion control (every exposure gets the same
    transform, and the fused output is inverse-warped back). The control is reported as
    a resampling and common-motion control, not pure blur.
  - Registered arms run registration at zero magnitude as well.
  - Raw and control at zero are computed once per scene and must equal the clean fusion
    bit for bit.
- **Methods:** Mertens, SPD baseline, SPD robust. Registration is shared across methods.
- **Scoring:**
  - MEF-SSIM against the clean pair; fused and inputs cropped by 24 px.
  - Registration endpoint error on a 5×5 interior grid.
  - A support check on every correction; failures stay in the denominator.

**Accept when:** 15 scenes × the complete grid (about 5,200 scored cases) are scored or
have recorded failures; curves of mean ± SD over scenes for each arm and method exist;
registration-error tables exist.

### P6 — CO6: dynamic, all 20 DeghostingIQA sequences

- **Methods and geometry:**
  - Mertens and SPD robust; baseline as a labelled extra.
  - The SPD reference is chosen by the authors' `selectRef` and recorded.
  - Geometry per D4.
- **Camera motion:** an input-only camera-motion audit at that geometry. Amended
  2026-11-12, after the audit (an input-only definition) and before any fusion: it flagged
  no scene, so the study defines no registered arm and refuses to run if the audit ever
  flags one. Registration itself is measured against ground truth in P5.
- **Scoring:**
  - MEF-SSIMd, the official code, sweeping all references as published;
  - the database's 179 readable outputs scored through the same path, whose per-scene
    SRCC must reproduce the M4 table;
  - our rank among the 9 database methods per scene;
  - no MOS is claimed for our outputs.
- **Visual:** moving-boundary crops, ours vs the database methods.

**Accept when:** 20/20 scenes × 3 methods are scored and the M4 reproduction check
passes.

### P7 — CO4: exposure count and selection, 30 SICE scenes

- **Selections,** from the owner's five-set [a, b, c, d, e] (luminance ranks):
  - two = [a, e]; three (wide) = [a, c, e]; five;
  - close = the owner's adjacent triple around the middle;
  - dark = [a, b, c]; bright = [c, d, e].
  - Rank adjacency is a spacing proxy, not measured EV.
- **Metrics:**
  - MEF-SSIM against the common five-set (primary; the same target for every count);
  - MEF-SSIM against each run's own inputs (labelled, not comparable across counts);
  - PSNR and luma SSIM against the SICE reference, with its caveat (references were
    picked from 13 methods' outputs, including Mertens and SPD-MEF);
  - a flag where any output reaches ≥ 35 dB PSNR against the reference.
- **Methods:** Mertens, SPD baseline, SPD robust.

**Accept when:** 30 scenes × 6 selections × 3 methods are scored or have recorded
failures.

### P8 — CO7: ablations and runtime

- **Ablation scenes:** 20 MEFB pairs (seed 1702) and 10 SICE scenes (seed 1703, five-set,
  1024 px).
- **Mertens grid (deduplicated):**
  - the 7 non-empty cue subsets (exponents 0/1);
  - the exponent cube {0.5, 1, 2}³;
  - total pyramid depth from 1 to each scene's default.
- **Measures:** MEF-SSIM, diagnostics, and both highlight measures. The depth
  observation is tested across all 30 scenes.
- **Runtime:**
  - separate timing set: 5 MEFB pairs at native size, and 3 SICE scenes at 512, 1024 and
    2048 px with K = 5 (never upscaled: P1_126 is 1280 px wide natively, so its largest
    cell runs at 1280 px; the runtime report lists it as its own row);
  - Mertens, SPD baseline, SPD robust, `MergeMertens`;
  - one process, numerical threads fixed; 1 warm-up and 5 repeats;
  - machine load recorded; seconds and seconds/MP.

**Accept when:** every grid cell is scored or has a recorded failure, and the runtime
table is complete.

### P9 — CO8: report and slides

- **Report:** `Project Report/report/` (LaTeX). Sections: methods, validation, static, exposure,
  misalignment, dynamic, ablations/runtime.
  - A capture-difficulty summary: separate panels with their own metrics.
  - A failure-case gallery, deviations from the proposal, and limitations.
  - Every number comes from a generated `numbers.tex`; figures come from scripts
    (≤ 500 KB each, ≤ 15 MB in total).
- **Slides:** `Project Report/slides/` (beamer).
- **Docs:** a reproduction guide (prerequisites, pins, data layout, full and audit
  commands, expected job counts) linked from the README.
- **Check:** every PDF page is rendered and read as an image.


### P10 — CO1: full regeneration and final audit

- A fresh clone, then `reproduce_all.py` for the full graph, resumable across sessions.
- Output hashes and scores are compared with the production runs.
- A CO checklist marks each outcome met / partial / blocked with evidence.
- Publish the final study reports and dashboard.

## 4. Known limits (reported, not fixed)

- `Wroclav_Pece10.jpg` is unreadable upstream. Dynamic replication covers 179 of 180
  outputs; all 20 source scenes are still used.
- The Brunswick row differs from the published value (0.833 vs 0.883). This is
  investigated once and reported either way.
- The historical settings behind MEFB's SPD-MEF outputs are unknown.
