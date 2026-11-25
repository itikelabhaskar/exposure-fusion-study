# M4 — metric bridge validation

Checks that our Python → MATLAB/Octave bridge (`mef.metrics.bridge`,
`matlab/mef_metrics_batch.m`) reproduces the published metric values before any of our
own fused images are scored. Owner: Sarthak (datasets, benchmarks, metrics).

| Script | Checks | Acceptance (PROTOCOL.md) | Output |
|---|---|---|---|
| `validate_mef_ssim.py` | MEF-SSIM on MEFB's own precomputed fused images vs `evaluationMetrics.mat` | M0: 4 decimal places on ≥ 5 pairs | `MEF_SSIM_CHECK.md` |
| `validate_mef_ssimd.py` | MEF-SSIMd on DeghostingIQA's own fused images vs MOS | M4: per-scene SRCC reproduces Fang et al. 2020 Table II | `MEF_SSIMD_CHECK.md` |

Both write raw scores and provenance to the git-ignored `results/m4/`; the `.md` tables
are generated, never hand-edited.

## Prerequisites

```sh
uv run python scripts/fetch_external.py mefb mef-ssimd mefb-fused deghostingiqa
uv run python scripts/build_manifests.py mefb deghostingiqa   # only if manifests change
```

GNU Octave 11.3.0 with the `image` package (2.20.0), or MATLAB via `MEF_RUNTIME=matlab`.
The bridge finds Octave on PATH or in the default Windows install locations; otherwise set
`MEF_OCTAVE` / `MEF_MATLAB` to the executable.

## What differs under Octave, and why

| Gap | Affects | Handling | Exact? |
|---|---|---|---|
| `imhistmatch` missing | MEF-SSIMd (and SPD-MEF) | `matlab/octave_compat/imhistmatch.m`, CDF approximation, now class-preserving (MEF-SSIMd passes `uint8`) | No. Octave MEF-SSIMd is labelled `approximate` |
| `strel('disk', 11)` is a true disk in Octave, MATLAB's is a periodic-line octagon | MEF-SSIMd region segmentation (`imopen`) | `matlab_disk_nhood.m` rebuilds MATLAB's footprint; a patched copy of `generate_intermediate.m` is written to ignored `external/mef-ssimd-octave/` | Construction reproduces the native N=21 facts in `Evaluation/m3/NOTES.md`; r=11 not yet compared with native `getnhood` |
| `imresize` has no antialiasing in Octave | The 5 DeghostingIQA scenes whose fused images are 1024 px (inputs resized to match) | Resize happens inside the runtime, recorded per job | No |
| None | MEF-SSIM | Official `mef_ms_ssim` unchanged | Expected exact |

## Facts established while building this (details in `PROTOCOL.md`)

- MEFB `_A` is the darker exposure in all 100 pairs; 17 names differ in case between
  `configImgs.m` and the files; 53 pairs are JPEG, so MEFB's stored fused images for those
  pairs (including SPD-MEF's) are JPEG-compressed too.
- `evaluationMetrics.mat` is images × methods × metrics (100 × 21 × 20) in
  `util/config*.m` order; `validate_mef_ssim.py` confirms the mapping by recomputation.
- MEF-SSIMd tries every exposure as reference and keeps the best dynamic score, so it
  needs no reference exposure from us.
- DeghostingIQA: 1 of 180 fused images (`Wroclav_Pece10.jpg`) is a truncated PNG upstream
  and cannot be read; 5 scenes' fused images are capped at 1024 px (MATLAB `imresize`
  ceil rounding), so the database's own convention is a 1024 px long side.
- Fang et al. 2020 Table II prints a mean MEF-SSIMd SRCC of 0.730; its per-sequence
  column averages 0.7316 (an earlier note here said 0.750, a misreading). We compare per scene.
