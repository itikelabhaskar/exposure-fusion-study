# Evaluation/m2: reproducing paper 1 (Mertens et al., Exposure Fusion)

Owner: Itikela Bhaskar. Milestone M2 in [PROTOCOL.md](../../PROTOCOL.md); team decisions in
[PROTOCOL.md](../../PROTOCOL.md) §1.

The method itself is implemented in `Code/mef/fusion/` (`pyramid.py`, `mertens.py`). This
folder holds everything about *reproducing and validating* it:

| File | Contents |
|---|---|
| `NOTES.md` | How the authors' code differs from the paper's text, and which conventions we match |
| `compare_reference.py` | Our implementation vs the authors' MATLAB/Octave output on `house`, intermediate by intermediate |
| `make_figures.py` | Regenerates every figure in the report from scratch |
| `figures/` | Small PNGs produced by `make_figures.py` (never hand-edited) |
| `REPORT.md` | What matched, what didn't and why, timings, and what is still open |

The authors' code is fetched (never committed) into `external/` by
`scripts/fetch_external.py`. Our MATLAB/Octave driver for it is `matlab/m2_reference.m`.
Raw outputs go to the git-ignored `results/m2/`.

Round 1 validates on the authors' `house` sequence only. Round 2 (all 100 MEFB pairs, CO2)
follows once M1 provides MEFB.

Run from the repository root:

```sh
uv run python scripts/fetch_external.py
uv run python Evaluation/m2/compare_reference.py
```

For the primary reference, use MATLAB or Octave with the image toolbox/package:
`addpath('matlab'); m2_reference`. The comparison automatically consumes
`results/m2/reference_octave/reference.mat` and/or
`results/m2/reference_matlab/reference.mat` when present. Legacy `reference/` is ignored.
The runner freezes `results/m2/sample_manifest.json` from input images before fusion.
It records file checksums, exposure order and fixed 64×64 input-selected crops.
All numerical comparisons use raw arrays; PNG display quantisation/clipping is excluded.
Raw JSON, CSV and NPZ results carry source hashes and environment provenance.

Regenerate all three demonstration figures and timings with one command:

```sh
uv run python Evaluation/m2/make_figures.py
```

The default is five repeats after a full warm-up at each of three resolutions.
`--skip-timings` regenerates only PNGs for a deterministic hash check. Figures include
fixed 100% crops, use lossless PNG compression, and enforce 400,000 bytes per PNG
and 2,000,000 bytes in total. Raw panels, timing samples and provenance stay in
`results/m2/demonstrations/`. Figure readings and timings are in `REPORT.md`.

Regenerate the Octave reference and compare with one command:

```sh
uv run python Evaluation/m2/compare_reference.py --run-octave
```

The installed Octave executable can be overridden with `--octave-executable`.
Runtime versions, image toolbox/package versions, MAT checksums and driver-source
hashes are recorded; each runtime writes its own output folder and driver log.

The comparison also runs controlled precision interventions on the same runtime-decoded
bytes, recording weight/fusion agreement, fixed thresholds, affected-pixel counts,
4×4 spatial counts and the largest contrast/weight discrepancies in comparison.json.
These diagnostic double work arrays do not alter package input/output precision.

Decoder diagnostics use signed RGB8 differences, per-channel/per-exposure statistics,
fixed grids/crops and an exact fused-error MSE decomposition including its cross term.
All thresholds, definitions and numbers are stored with the comparison provenance.

MATLAB R2026b Update 1 with Image Processing Toolbox 26.2 and Octave 11.3.0/image
2.20.0 are installed and verified. Regenerate both native references and compare
all available outputs with one command:

```sh
uv run python Evaluation/m2/compare_reference.py --run-octave --run-matlab
```

Use --matlab-executable or --octave-executable to override installed executable paths.
The MATLAB driver refreshes results/m2/matlab_availability.json from the native
runtime, including release, toolbox version and function availability; the runner
adds driver/MAT hashes, execution status and UTC time. Direct MATLAB/Octave input,
cue, weight and fused-array agreement is also recorded, with exposure order checked.
These native comparisons include each runtime's decoder and grayscale conventions.

## Round-2 handoff (not started)

The current CLI intentionally loads only the author's four-image sample. A separate
authorised batch-validation task must consume M1's handoff for all 100 official pairs.
Needed: 200 original input files in ignored data/mefb/; a committed UTF-8 JSON manifest
(or equivalent agreed TOML) with official IDs, explicit dark-to-bright order, original
file hashes, bit depth/format, native dimensions, raw/static partition, decoding and
resize policy, and input-selected fixed crops; plus the documented M1 loader/config
that yields float32 RGB (2,H,W,3). Preserve original hashes if a canonical lossless
decoder bridge is supplied. Keep algorithm-only and original-decoder results separate.
The full proposed handoff schema is in the task-folder OPEN_QUESTIONS.md. No benchmark
image or manifest was fetched or loaded by this update, and no outcome count is lowered.

Regenerate the all-supported-depth fixed-crop diagnostic table (DEPTH.md) and raw
JSON/provenance with `uv run python Evaluation/m2/depth_diagnostics.py`. Brightness is
mean RGB after display clipping; raw counterparts are retained; these are diagnostics.
