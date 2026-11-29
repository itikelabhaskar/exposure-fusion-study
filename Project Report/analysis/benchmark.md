# Datasets and metrics: what each one tests, and what it cannot see

Summary page for the benchmark (plan item 3.1–3.3). Results of every study are on the
Benchmarks page; comparisons with published numbers on Against the papers.

## Datasets

| Dataset | What is in it (as used) | What it tests | Why chosen | Limits |
|---|---|---|---|---|
| **MEFB** (Zhang 2021) | 100 static scenes, each one under- and one over-exposed photo, native size; MEFB also ships 21 other methods' fused outputs and their stored scores | Static fusion with the hardest case: only two, extreme exposures | The standard MEF benchmark, so our numbers sit next to many published methods | Two exposures only; 41 pairs fail the team's alignment screen (residual camera shift); 8 show possible small motion (hand check) |
| **SICE subset** (Cai, Gu & Zhang 2018) | 30 scenes from tripod-captured brackets, long side capped at 1024 px; sets of 2, 3, 5 exposures and three different triples; a curated reference image per scene | How results change with the number and spacing of exposures | The only set with long brackets and a reference image | The reference was picked by people from 13 methods' outputs (incl. Mertens and SPD-MEF), so PSNR/SSIM against it is only a rough check |
| **DeghostingIQA** (Fang et al. 2020) | 20 hand-held dynamic scenes (people, cars, leaves) of 3–10 exposures (12 scenes have 3); 9 published deghosting methods' outputs with human opinion scores (MOS) | Ghosting from real object motion | The only dynamic MEF set with human scores, and the source of MEF-SSIMd | MOS exist only for the database's images, not for ours; one published image is corrupt upstream (Wroclav, Pece10) |
| **Controlled misalignment** (15 MEFB pairs) | Pairs that pass the alignment screen, one exposure shifted (0.25–4 px) or rotated (0.1–1°); raw, ECC- or SIFT-registered, and a control that moves both | Residual camera shake, separated from object motion | Real hand-held data mixes shake with motion; this isolates shake with a known amount | Simulated global motion; no parallax or rolling shutter |

## Metrics

**MEF-SSIM** (Ma, Zeng & Wang 2015; MEFB's official MATLAB code). For each local patch it
builds a "desired" patch from the inputs: the largest contrast among them, and a structure
that is a weighted average of the inputs' structures. It then scores how well the fused
patch's structure matches it (SSIM's structure term, 11×11 Gaussian window), at 3 scales.
- Sees: lost local structure and contrast; noise; halos that change structure.
- Does not see: **colour** (inputs and output are converted to grey first);
  **overall brightness** (local means are not compared); and, by design, it treats
  inconsistent inputs as something to blend: where input structures disagree it lowers
  its weighting exponent, so the desired patch becomes an average. **Ghosting is
  therefore rewarded** and a method that commits to one exposure is penalised (the
  reason MEF-SSIMd exists; see Can we trust the metrics?).

**MEF-SSIMd** (Fang et al. 2020; official MATLAB code). Splits the scene into static and
dynamic regions by checking each exposure against a reference (histogram matching, the
same idea as SPD-MEF). Static regions are scored like MEF-SSIM; dynamic regions are scored
against structures that are consistent with the reference. Every exposure is tried as the
reference and the best is kept; the final score is the average of the static and dynamic
parts.
- Sees: ghosts in moving regions.
- Does not see: colour; the relative size of the moving region (the two parts count
  50/50 whatever their area).
- Shares ingredients with robust SPD-MEF (a reference exposure, histogram matching,
  strength weighting with p = 4), so it favours SPD-MEF-like outputs by construction.

**Supplementary.** PSNR and SSIM against SICE's reference image (rough agreement with a
human pick, not ground truth). Diagnostics on every output: mean brightness, share of
near-black (≤ 0.02) and near-white (≥ 0.98) pixels, Laplacian variance (sharpness).

## Is our use of the metrics correct?

Yes, on every check made (`Project Report/analysis/code_audit_pipeline.md`): both are called
exactly as their official code calls them; the scored image is the saved RGB8 output; all
2,100 MEF-SSIM values MEFB stores for its 21 methods are reproduced to 5e-6; MEF-SSIMd's
agreement with human scores reproduces the paper's (0.7362 vs 0.730). The re-run of all
100 MEFB pairs with the authors' MATLAB code on a second machine gives the same study means
to four decimals (`Project Report/analysis/crosscheck.md`).
