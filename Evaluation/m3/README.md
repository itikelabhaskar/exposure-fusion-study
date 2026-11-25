# Paper-2 reproduction preparation

Prepared on branch paper2 for the milestone owner to review and adopt. The frozen
proposal and full benchmark remain unchanged. Third-party code and sample pixels
stay under ignored external; raw native/port outputs stay under results/m3.

Fetch/verify: uv run python scripts/fetch_external.py spd-mef mef-ssimd

NOTES.md will audit conventions; m3_reference.m will run native references;
comparison/figures/report follow the Evaluation/m2 structure. No benchmark input is used.

```sh
uv run python Evaluation/m3/compare_reference.py
uv run python Evaluation/m3/make_figures.py
```

First regenerates COMPARISON.md and comparison JSON/arrays from isolated native
exports. Add --run-matlab --run-octave --run-precision to regenerate references and
the labelled common-input numerical intervention too. The native robust output is
checked against the unchanged author entry point. Baseline native output is a
labelled derived gate override; upstream exposes only robust. Octave is approximate.

Second regenerates three PNGs and TIMING.md: p={1,4,8}, N={11,21,31}, stride fixed
at two, both variants, five timed repeats after one warm-up each. All timings stay,
including high variance. No quality-based parameter selection. Raw outputs stay in
results/m3. The archive and dynamic sources are byte-identical aliases of one scene.

[REPORT.md](REPORT.md) starts with the teammate summary and states sample parity,
source/paper deviations, provenance and owner-review/full-benchmark limits.
