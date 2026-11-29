# Proposal audit (frozen proposal vs delivered work)

Audited 2026-11-30 against `main` @ 957245b (read-only checkout). Version of record:
`Project Report/Proposal/Multi_Exposure_Image_fusion_revised_proposal.pdf` (3 pp, built 2026-10-01).
`Project Report/Proposal/dip_proposal.tex` agrees with the PDF in every section (word-level comparison of
`pdftotext` output; only hyphenation and preamble differ). `results/` is absent on this machine,
so every judgement below rests on committed reports, `Evaluation/analysis/numbers.json` and manifests.

**Updated 2026-11-30 (`main` @ c22b460):** after the fixes in §2, the Status and Notes columns
below show the current state; §2 keeps the original findings with their resolutions, and §3
lists what remains. Line references in §2 point to the audited commit.

Status key: **Done** delivered as promised (or more); **Partial** part missing; **Not done**;
**Changed** delivered in a different form. "Recorded" = the change is written down with a reason.

The proposal contains **no explicit hypotheses and no timeline/milestone dates** (checked in both
.tex and PDF). Implicit expectations are listed under §1.2; PROTOCOL.md phases P1-P10 are internal.

## 1. Promise-by-promise table

### 1.1 Committed Outcomes (§8.3)

| Promise (proposal §) | Status | Evidence | Notes |
|---|---|---|---|
| CO1 Documented Python implementation, pinned deps, single script reproducing every result (§8.3.1) | Done | `scripts/reproduce_all.py`; `Project Report/REPRODUCE.md`; `pyproject.toml`+`uv.lock`; `Evaluation/project/REGENERATION.md`: 7339 generated images bit-identical, 179 supplied identical, 1 failed (disclosed), 7968 equal scores, 2007 of 2007 report numbers identical | Regeneration verified commit `418a59578421` (REGENERATION.md:5); the report and slides name that commit and state that the fusion code (`Code/mef/fusion`) is unchanged since (C6). Runtime numbers are not covered (timings differ by design). |
| CO2 Validation: our Mertens vs `MergeMertens`, our SPD-MEF port vs authors' precomputed results, all 100 MEFB pairs (§8.3.2) | Done (exceeded) | `Evaluation/validation/REPORT.md:10-15`: Mertens vs MergeMertens 99/100 >= 40 dB (min 36.40, sculpture explained at 145.3 dB, :38); Mertens vs authors' MATLAB 100/100 (min 56.98); SPD baseline 100/100 (min 105.87), robust 100/100 (min 105.82) vs authors' code, "parity"; vs MEFB's precomputed images robust closer on 98/100, median margin 17.04 dB (:23-32) | Port vs MEFB's precomputed images is reported as consistency (median 48.50 dB, min 22.62), not as a 40 dB parity test; parity is against the authors' code run locally, which matches §8.2 "verified against the authors' output on identical inputs". Fallback (§8.4) not needed. |
| CO3 Static comparison of both methods on full MEFB (§8.3.3) | Done | `Evaluation/static/REPORT.md:9-25`: 300/300 cases; Mertens 0.9757, SPD baseline 0.9770, robust 0.9400; primary contrast +0.0013, CI [-0.0007, +0.0034], p 0.447, 54/0/46 | Baseline primary on static data (PLAN D5, reason recorded). |
| CO4 Exposure count + selection on >= 20 documented SICE sequences at 2, 3, 5 exposures, PSNR/SSIM vs reference (§8.3.4) | Done (exceeded) | `Evaluation/exposure/REPORT.md:9-69`: 30 scenes, 540/540 cases, 990/990 metric jobs; two/three/five + close/dark/bright; PSNR and luma SSIM tables; 0 outputs >= 35 dB | 30 > 20 (PLAN D3). PSNR/SSIM via fixed Python definitions (PLAN D1 amendment, recorded). SICE references include Mertens/SPD outputs: caveat stated (REPORT.md:7). "Closely spaced" is by luminance rank, not measured EV (PROTOCOL.md:239); this caveat is not in the exposure REPORT or report. |
| CO5 Misalignment study on >= 15 static scenes over a fixed set of magnitudes (§8.3.5) | Done | `Evaluation/misalignment/REPORT.md:9`: 15 scenes, 5220/5220 cases; schedule {0,.25,.5,1,2,4} px, {0,.1,.25,.5,1} deg, 3 seeds (PLAN D2); `Evaluation/manifests/misalignment_scenes.json` (eligible_count 59, 15 + 3 reserves) | Scenes are two-exposure MEFB pairs, not multi-exposure "stacks" (§4.2.5, §8.2); stated as a limitation (closing.tex:95-96). Pre-definition one-scene audit disclosed (REPORT.md:15, closing.tex:81-84). |
| CO6 Dynamic comparison on all 20 DeghostingIQA sequences, MEF-SSIMd, "checked against the database's MOS" (§8.3.6) | Changed | `Evaluation/dynamic/REPORT.md:9-29`: 239/240 cases (1 unreadable upstream); robust 0.9632, Mertens 0.8286, baseline 0.8478; robust-Mertens +0.1346, 20/0/0; MEF-SSIMd-MOS SRCC mean 0.7362 (published 0.730 / 0.7316); 18/20 scenes within 0.001 | MOS exists only for database images, so "checked against MOS" became metric validation (SRCC) + rank among the 9 database methods (median rank 1.5). Recorded in PROTOCOL.md:226, dynamic REPORT.md:7, studies.tex:23-24 and the report's deviation list (closing.tex, C15). Brunswick 0.833 vs 0.883 unexplained, stated as open in studies.tex. |
| CO7 Ablations on Mertens weights and pyramid depth; runtime for both methods (§8.3.7) | Done | `Evaluation/ablation/REPORT.md:9`: 1219/1219 cases (7 cue subsets, {0.5,1,2}^3 exponents, depth 1..default; 20 MEFB + 10 SICE); `Evaluation/runtime/REPORT.md:9-40`: 56/56 cells, 4 methods | Runtime grid: PROTOCOL.md:262-263 says 3 SICE scenes at 512/1024/2048; REPORT shows 2048 px with 2 scenes and a 1280 px row with 1 scene; explained in studies.tex and PROTOCOL.md (P1_126 is 1280 px natively, never upscaled; C13). |
| CO8 Final report and presentation incl. failure cases (§8.3.8) | Done | `Project Report/report/report.pdf` (10 pp), `Project Report/slides/slides.pdf` (12 pp); failure-case section closing.tex:24-62; slides.tex:152-167 | The contradictions and over-strong claims found in §2 are all corrected. |

### 1.2 Research question, goal, implicit expectations

| Promise (proposal §) | Status | Evidence | Notes |
|---|---|---|---|
| RQ: compare in **image quality** (§2) | Done | MEF-SSIM / MEF-SSIMd in every study (static, misalignment, exposure, ablation, dynamic REPORTs) | |
| RQ: compare in **detail preservation** (§2) | Partial (recorded) | Report diagnostics paragraph (validation_static.tex, from `Evaluation/static/REPORT.md:60-66`): Laplacian variance with the caveat that robust's higher value partly reflects speckle; texture crops `Evaluation/static/figures/crops_texture.jpg` | Covered for the static study only; no separate detail-preservation section. The report's deviation list states that the diagnostics are descriptive and static-only. |
| RQ: compare in **computational cost** (§2) | Done | `Evaluation/runtime/REPORT.md`; studies.tex:145-154 | |
| RQ: **robustness to alignment errors** (§2) | Done | CO5 | |
| RQ: **robustness to object motion** (§2) | Done | CO6 | |
| Performance as a function of capture difficulty, aligned -> misaligned -> motion (§2, §6) | Done | `Evaluation/analysis/figures/difficulty.png`; closing.tex:1-22; slides.tex:147-150 | Panels use different metrics/data; stated in caption. |
| Goal: "whether patch-level structural information provides an advantage under imperfect capture" (Abstract) | Done | closing.tex:18-24 | Answer is conditional: the baseline is tied with Mertens on static pairs and slightly ahead under a 4 px shift and on dynamic scenes; the consistency test is what helps with motion (C1 corrected). |
| Characterise why / when / under what conditions each method succeeds or fails (§6, §7) | Done | closing.tex:24-62; `Evaluation/project/VISUAL_QA.md`, `VISUAL_QA_SAMPLE.md` | Several mechanisms are labelled "plausible, not tested" (studies.tex:137-138, closing.tex:54-55). |
| Implicit: traditional methods work well on aligned static scenes (Abstract) | Done (supported) | static means 0.9757 / 0.9770 | |
| Implicit: misregistration -> double edges, motion -> ghosting (Abstract, §1) | Done (supported) | `Evaluation/misalignment/figures/double_edges.jpg`; `Evaluation/dynamic/figures/ghosting.jpg` | |

### 1.3 Datasets (§4.1, §8.1)

| Promise | Status | Evidence | Notes |
|---|---|---|---|
| MEFB: 100 static pairs + toolkit, standardised two-exposure benchmark, same preprocessing/pipeline/metrics for both methods | Done | `Evaluation/manifests/mefb.json`; static 300/300; all 2100 stored MEF-SSIM values reproduced, max diff 5.0e-6 (`Evaluation/m4/MEF_SSIM_CHECK.md`, PROTOCOL.md:79-80) | MEFB at native size (PLAN D4). |
| MEFB 21 published algorithms as context (§8.1) | Done | `Evaluation/static/REPORT.md:29-56` (Mertens added, rank 1 of 22) | Context only, not controlled; 53 JPEG pairs. |
| SICE: 589 sequences, 4,413 images, 3-18 exposures; documented subset of static sequences | Changed (recorded) | `Evaluation/manifests/sice_subset.json`; PROTOCOL.md:43-45; closing.tex:73-75 | Archives hold 4,800 entries, K up to 28 (recorded). Subset includes outdoor scenes; residual shift up to about 1 px at study size stated as limitation (closing.tex:99-100). SICE capped at 1024 px (D4). |
| DeghostingIQA: 20 dynamic sequences, 9 methods' outputs (180), MOS | Done | `Evaluation/manifests/deghostingiqa.json`; dynamic REPORT.md:9-45 | 179/180 readable (`Wroclav_Pece10.jpg` truncated upstream; recorded). |

### 1.4 Methods / implementation (§3, §8.2, §8.4)

| Promise | Status | Evidence | Notes |
|---|---|---|---|
| Mertens from scratch in Python: C/S/E maps, normalisation, Gaussian/Laplacian blending (§8.2) | Done | `Code/mef/fusion/`; validation 100/100 vs authors (min 56.98 dB) | |
| SPD-MEF ported, static and robust variants, verified on identical inputs (§8.2) | Done | parity 100/100 both variants (min 105.87 / 105.82 dB) | Baseline = authors' robust code with replacement disabled (only robust is released; closing.tex:97-98). |
| Misalignment harness from scratch; registration via OpenCV ECC + feature-based (§8.2) | Done | `Code/mef/align/`; misalignment REPORT.md:56-81 (ECC mean 0.208 px, SIFT 0.189 px, 0 failures) | |
| Diagnostics, runner, manifest format, ablation grid, timing harness, regeneration scripts (§8.2) | Done | `Code/mef/metrics/diagnostics`, `Code/mef/experiments/engine.py`, `Evaluation/manifests/`, `Evaluation/runtime/benchmark.py`, `Evaluation/analysis/analyze.py` | |
| Metrics used as published, not reimplemented; MEF-SSIM path also runs in Octave (§8.1, §8.4) | Changed (recorded) | PLAN D1; PROTOCOL.md:118-122 | All reported scores from MATLAB; Octave is development-only (MEF-SSIMd/SPD need compat shims). |
| Fallback: authors' code generates SPD results if port lacks parity (§8.4) | Not needed | validation decision "parity" | |
| No new algorithm, no HDR/tone mapping (§8.4) | Done (respected) | report.tex intro; PROTOCOL.md §2 | |

### 1.5 Metrics and visual evidence (§5)

| Promise | Status | Evidence | Notes |
|---|---|---|---|
| MEF-SSIM main metric for aligned static | Done | all MEFB/SICE studies | Misalignment scores against the clean pair (24 px margin), a design choice of PLAN P5. |
| MEF-SSIMd for dynamic | Done | dynamic REPORT.md | |
| Laplacian variance and local contrast as diagnostics | Partial (recorded) | report diagnostics paragraph (validation_static.tex) from `Evaluation/static/REPORT.md:60-66`; computed per case in every study (e.g. `Code/mef/experiments/studies/dynamic.py:84`) | Summarised for the static study only (C4); not summarised for misalignment, dynamic, exposure. |
| Clipping statistics (near-black / near-saturated %) (§5, also in Abstract) | Partial (recorded) | report diagnostics paragraph (near-black Mertens 2.70 % vs baseline 0.77 %, robust 0.75 %; near-white 1.54 / 1.43 / 2.12 %); ablation highlight near-white (ablation REPORT.md:101-136, slides) | Static study only; listed as a change against the proposal in the report's deviation list (closing.tex, "Clipping statistics"). |
| Runtime | Done | runtime REPORT.md | |
| Fixed side-by-side crops: clipping | Done | static highlights/shadows crops | |
| ... texture/detail loss | Done | `Evaluation/static/figures/crops_texture.jpg` | |
| ... seams | Partial | no seam crop category or seam finding; nearest is depth-1 "speckled, blotchy" output (studies.tex, VISUAL_QA.md:63-66) | Minor; not addressed. |
| ... halos | Done | edge/halo crops (`disagreements.jpg`, `crops_edges.jpg`); lamp halo (closing.tex:50-51) | |
| ... ghosting and double edges | Done | `dynamic/figures/ghosting.jpg`, `misalignment/figures/double_edges.jpg` | |
| PSNR and SSIM only where a valid reference exists, reported separately | Done | exposure REPORT.md:35-55 (SICE only) | |

### 1.6 Experimental factors and studies (§4.2, §6, §7)

| Promise | Status | Evidence | Notes |
|---|---|---|---|
| 1 Number of exposures 2/3/5 (both methods) | Done | exposure REPORT.md:13-19, :61-68 | 2->3 +0.1610/+0.1739/+0.1380; 3->5 +0.0227/+0.0235/+0.0219 (Mertens/baseline/robust). |
| 2 Exposure selection: closely spaced vs extreme | Done | close/dark/bright/wide (exposure REPORT.md:20-22, :63-69) | Spacing = rank proxy (see CO4). |
| 3 Mertens weighting: relative importance of C/S/E | Done | ablation REPORT.md:23-54, :66-99 | |
| 4 Pyramid depth | Done | ablation REPORT.md:15-22, :60-70 | |
| 5 Alignment: aligned vs controlled residual errors on static stacks | Done | CO5 | Two-exposure pairs only. |
| 6 Motion: static vs dynamic | Done | CO6 + difficulty figure | No registered dynamic arm (camera-motion audit flagged 0 scenes; PLAN P6 amendment, recorded). |
| Clean first, then progressive perturbation (§4.2) | Done | misalignment schedule; difficulty figure | |
| Component analysis: "which components are responsible" (§6) | Done | Mertens ablations; robust vs baseline isolates the consistency test (studies.tex:48-51) | |

### 1.7 Deliverables "already available" used as provided (§8.1)

| Promise | Status | Evidence | Notes |
|---|---|---|---|
| MEFB toolkit / MEF-SSIM, authors' MEF-SSIMd used exactly as published | Done | `Evaluation/m4/MEF_SSIM_CHECK.md`, `Evaluation/m4/MEF_SSIMD_CHECK.md` | Pinned commits in PROTOCOL.md:50-58. |
| Authors' SPD-MEF code, MEFB precomputed SPD-MEF, `MergeMertens` as correctness references | Done | validation REPORT.md | |

## 2. Contradictions and claims stronger than the evidence

| # | Where | Conflict | Severity |
|---|---|---|---|
| C1 | `Project Report/report/sections/closing.tex:18-20` ("Patch-level structural information does not by itself make fusion better or more robust (the baseline behaves like Mertens throughout)") | Same report says baseline "stays slightly ahead of Mertens under misalignment" (`misalignment.tex:29-33`): raw 4 px +0.0191, CI [+0.0091, +0.0305], 14/0/1 (`Evaluation/misalignment/REPORT.md:53`); dynamic baseline-Mertens +0.0192, CI [+0.0084, +0.0304], p 0.005, 15/0/5 (`Evaluation/dynamic/REPORT.md:28`). Small but CIs exclude zero, so "throughout" is too strong. | High (it is the answer to the RQ) |
| C2 | `Evaluation/project/VISUAL_QA.md:74-77` (robust-worst scenes "NoiseCam, Office, ProfJeonEigth, Men"; "Men: three overlapping copies") | `Evaluation/dynamic/REPORT.md:53` and the figure `Evaluation/dynamic/figures/robust_worst.jpg` show NoiseCam, Office, **Lady**, ProfJeonEigth. QA log describes a scene not in the figure. | Medium |
| C3 | `PROTOCOL.md:87-89` ("robust port is closer to the published `*_SPD_MEF` images (28-32 dB) and the baseline to `*_PWA` (30-31 dB)") | `Evaluation/validation/REPORT.md:27-32`: robust vs MEFB's image median 48.50 dB, baseline 30.03 dB; no PWA comparison in the validation report. Stale round-1 fact in the "established facts" list. | Medium |
| C4 | `Project Report/report/sections/methods.tex:54-56` (diagnostics "are reported as diagnostics") | No diagnostic numbers anywhere in report or slides; only `Evaluation/static/REPORT.md:60-66`. Proposal Abstract and §5 list clipping statistics as an evaluation measure. | Medium |
| C5 | `closing.tex:114-115` ("Every number in this report is generated from recorded runs"), `Evaluation/project/status.json:177` ("every number generated from numbers.json") | Hand-typed numbers not from `numbers.tex`: 59 (`misalignment.tex:4`), "about 0.01" (`misalignment.tex:54`), 10 of 64 (`studies.tex:11`), 0.730 (`studies.tex:20`), 0.833/0.883 (`studies.tex:23`), 105 dB (`validation_static.tex:31`, `closing.tex:108`), 145 dB (`validation_static.tex:48`, `slides.tex:62`), "13 classical, 8 learned" (`methods.tex:73`), "four of six" (`closing.tex:53`). All checked and consistent with their sources (manifests, m4, validation, VISUAL_QA), but the claim is literally false and REGENERATION's "2007 of 2007" only covers `\R{}` numbers. | Low |
| C6 | `closing.tex:115-118`, `slides.tex:49-50` (fresh clone "reproduced every fused image bit for bit") | True for commit `418a59578421` (`Evaluation/project/REGENERATION.md:5`); final `main` 957245b has 12 changed code files since (runner, bridge, provenance, reproduce_all, benchmark, analyze). Fusion code unchanged; claim should name the commit. | Low |
| C7 | `Project Report/report/report.tex:26`, `closing.tex:107`, `slides.tex:41` ("both implemented from scratch") | Proposal §8.2 says SPD-MEF is "ported"; `methods.tex:44-46` itself calls it "our port ... follows the authors' code". | Low |
| C8 | `abstract_results.tex:3-4`, `closing.tex:14`, `slides.tex:171-172` ("both means exceed the stored scores of MEFB's 21 archived method outputs") | Abstract gives it without the "context only / others' settings / 53 JPEG pairs" caveat that `validation_static.tex:74-78` gives; Mertens 0.9757 vs FMMEF 0.9737, no test. | Low |
| C9 | `studies.tex:92-94` (both SPD-MEF variants "agree slightly better than Mertens at two and three exposures (PSNR ...)") | Luma SSIM reverses at three: Mertens 0.9332 vs 0.9287 / 0.9235 (`Evaluation/exposure/REPORT.md:51`); no paired test for PSNR/SSIM. | Low |
| C10 | `studies.tex:83-84` ("with only two exposures robust SPD-MEF holds up best", 0.8203 vs 0.8024) and `studies.tex:89-91` ("dark-end triple is clearly worse than the bright-end one") | No paired contrast reported for either (exposure REPORT.md:59-69 has none); SDs 0.13-0.15 at two. `VISUAL_QA.md:136-137`: dark triple "much darker only in P1_309; elsewhere it looks close to the others". | Low |
| C11 | `PROTOCOL.md:196` ("2->3 exposures +0.15, 3->5 +0.02") | Exposure REPORT.md:62,65,68: +0.1610, +0.1739, +0.1380; +0.15 matches none of them. | Low |
| C12 | `studies.tex:145` and `Project Report/REPRODUCE.md:123` ("idle machine") | `Evaluation/runtime/REPORT.md:9`: CPU load before/after 10.0 % / 0.0 %. | Low |
| C13 | `PROTOCOL.md:262-263` (3 SICE scenes at 512, 1024, 2048 px) | `Evaluation/runtime/REPORT.md:33-40`: 1280 px row with 1 scene, 2048 px with 2 scenes; not explained in REPORT or report. | Low |
| C14 | `Evaluation/project/status.json:60` ("first among readable database outputs on 10/20") | Not in any generated report or `numbers.json` (only median rank 1.5); untraceable as written. | Low |
| C15 | `closing.tex:64-89` deviation list | Mixes proposal deviations with internal-plan deviations: the proposal states no resolution cap, no dynamic registration and no PSNR/SSIM implementation, yet these are listed; while the real proposal-level change (CO6 MOS reinterpretation) and the unreported diagnostics are missing. `closing.tex:67` "nothing was quietly reduced" is true for quantities only. | Low |
| C16 | `Evaluation/m2/REPORT.md:567-568`, `Evaluation/m3/REPORT.md:283-285`, `Evaluation/m8/REPORT.md:144-147` | Round-1 reports still say the 100-pair validation is open / "This pilot does not meet CO5"; superseded by P3/P5 but not marked as historical. | Low |

**Status (2026-11-30, branch `rachit/analysis-dashboard`, merged to `main`).** Every item is
now resolved in the report, slides and records:
- C1, C2, C3, C7, C11, C12: corrected earlier (closing.tex, VISUAL_QA.md, PROTOCOL.md, report, slides).
- C4: diagnostics paragraph in the static section (validation_static.tex), from `Evaluation/static/REPORT.md`.
- C5: the claim now reads "every run-derived number (2,007)", naming the hand-typed counts and bounds (closing.tex, slides.tex, status.json).
- C6: report and slides name the regenerated commit `418a595` and state that the fusion code is unchanged since.
- C8: abstract and conclusions mark the MEFB comparison "context only, not a controlled comparison".
- C9, C10: paired tests computed from the cited exposure run and stated (two exposures: robust − Mertens +0.018, CI [+0.004, +0.033], p 0.12, 18/30; dark − bright −0.057, CI [−0.080, −0.039], 29/30 lower; reference agreement better for SPD-MEF at two exposures, not detectable at three), with the visual caveat for the dark triple.
- C13: runtime paragraph and PROTOCOL.md explain the 1,280 px row (P1_126 is 1,280 px natively, never upscaled).
- C14: the "first on 10/20" count is verified against the run's scores.csv and documented in motion.md; status.json cites it.
- C15: the deviation list is split into changes against the proposal (now including CO6's MOS reinterpretation and the clipping statistics) and choices the proposal left open.
- C16: the round-1 reports m2, m3 and m8 carry a "Historical, superseded by …" note.
- CO4 spacing proxy: the report now states that "closely spaced" means adjacent in brightness order.

## 3. What is left (proposal scope only)

Updated 2026-11-30 after the fixes above. Nothing required by CO1-CO8 is open. Remaining gaps,
all minor and none hidden:

1. Diagnostics (Laplacian variance, local contrast, near-black/near-white %) are summarised for
   the static study only; the report says so in its deviation list.
2. No seam-focused crop or finding (§5), and no separate detail-preservation section (RQ); the
   static diagnostics paragraph and the texture crops are the evidence.
3. Known open item, stated in the report: Brunswick SRCC 0.833 vs 0.883, unexplained.
4. One of 180 published DeghostingIQA images (`Wroclav_Pece10.jpg`) is truncated upstream;
   disclosed, and all 20 sequences were used for our methods.

## 4. Already beyond the proposal / future work to label as extensions

Already delivered beyond the proposal:
- Mertens validated against the authors' MATLAB code (proposal promised `MergeMertens` only); all 2100 stored MEFB MEF-SSIM scores reproduced; Fang et al. per-scene SRCC reproduced.
- Robust SPD-MEF run in every static/misalignment/exposure study, and baseline in the dynamic study; robust patch-acceptance measurement.
- Common-motion control arm, registration endpoint-error tables, camera-motion audit for DeghostingIQA.
- Re-scoring and ranking of the database's 9 dynamic methods.
- Paired statistics protocol (bootstrap CI, Wilcoxon, win/tie/loss; PLAN D8), MEF-SSIM vs own inputs, near-reference flag.
- Depth-highlight near-white diagnostic; `MergeMertens` and resolution scaling in the runtime benchmark.
- Provenance checker, fresh-clone bit-identical regeneration, offline status dashboard, three independent reviews, retrospective visual-QA sample.

Future work to label as extensions (none is promised by the proposal):
- Hyperparameter sweeps beyond Mertens cues/exponents/depth (e.g. Mertens sigma, SPD-MEF p, N, stride, T_s, T_m, sigma_g, sigma_l).
- Adaptive / per-scene parameter selection (note §8.4: the project "does not propose a new fusion algorithm"; frame it as analysis, not a new method).
- Deeper failure analysis beyond the CO8 failure-case section (extends §6/§7 objective; label as extension of CO8).
- A related-work section (the proposal and report have none beyond the 7 references).
- A new analysis dashboard (the existing P2 dashboard is itself beyond the proposal).
- SPD-MEF ablations, registered dynamic arm, larger misalignment (> 4 px / > 1 deg) or multi-exposure-stack misalignment, subjective tests.
