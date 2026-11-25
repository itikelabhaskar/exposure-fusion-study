# Misalignment harness and single-sample pilot

> **Historical (round 1 pilot).** Superseded by the full misalignment study, `Evaluation/misalignment/REPORT.md` (15 scenes, 5,220 cases, CO5 met). "This pilot does not meet CO5" below describes the pilot only.

## For teammates: what this means

We built a tool that deliberately shifts or rotates selected photos.
We then tested two ways to line them back up, before blending the photos.
Equalising brightness worked more reliably than using edges on this example.
The edge-based input failed often on the darkest photo; all failures are kept.
At the largest shifts, lining up reduced the change from the original blended image.
That measures repeatability of this blend, not whether the picture looks better.
Even the no-relative-motion control changes because resampling changes pixels.
This is one example, with one blending method and no fusion-quality score.
The full study still needs at least 15 scenes, both methods and the official score.

## Design and scope

Date: 2026-11-06. Built on top of the paper-1 work (branch `paper1`).
The complete prior-to-measurement protocol is [DESIGN.md](DESIGN.md); committed
configuration is [pilot.toml](pilot.toml). Native sample: four RGB 752×500 photos.
Reference is upper-middle index 2; all other exposures get independently seeded
translations or centre rotations. Five seeds: 1701–1705. Translations are
0,0.25,0.5,1,2,4px; rotations 0,0.1,0.25,0.5,1°. Schedule is provisional D2.
Bilinear reflect101 warping, exact identity bypass, moving-to-reference correction
matrices, fixed 24px scoring crop and interior 5×5 endpoint grid.
All raw matrices/statuses/runtimes are retained in ignored results/m8.

## Registration evidence

990 attempts; every method/preprocessing/magnitude/exposure/seed included.
Endpoint error compares the estimated correction with the known injected inverse,
in original pixels. Five-seed mean ± SD tables, with three non-reference exposures
averaged within each seed, are in [REGISTRATION.md](REGISTRATION.md).
The pooled summary below keeps failures via identity, with success-only mean separate.

| Method | Preprocessing | Mean all EPE px | Mean success EPE px | Failed / attempted |
|---|---|---:|---:|---:|
| ecc_affine | equalized | 0.4438 | 0.4438 | 0 / 165 |
| ecc_affine | gradient | 3.7096 | 4.7594 | 53 / 165 |
| ecc_euclidean | equalized | 0.4175 | 0.4175 | 0 / 165 |
| ecc_euclidean | gradient | 6.6981 | 8.8627 | 49 / 165 |
| sift | equalized | 0.4519 | 0.4519 | 0 / 165 |
| sift | gradient | 0.9912 | 0.7320 | 55 / 165 |

All 157 gradient-preprocessing failures are on the darkest exposure: 49/55
Euclidean ECC, 53/55 affine ECC and 55/55 SIFT. None were dropped. Equalised
luminance has zero failures across all 495 attempts and is selected for all three
methods before the fusion pilot, by the predeclared all-attempt endpoint rule.
Euclidean ECC is the primary pilot correction because the injected motion is rigid;
affine is evaluated separately, not discarded. ECC records correlation and null
actual iteration count (OpenCV does not expose it); SIFT records matches/inliers.

Zero-magnitude estimates can include photometric model bias or intrinsic sample
misalignment. This is not proof that the native photos have exact alignment.
Five seeds reuse this scene, and rotation sign patterns can repeat; their SD is
seed variability, never uncertainty across independent scenes.

## Fusion pilot: deviation from the aligned fusion

All 220 outputs use unchanged default fusion parameters. PSNR/SSIM below are
**deviation from the aligned fusion**, not fusion quality. Laplacian variance is
a diagnostic and never ranks methods. Mean ± sample SD (ddof=1) over five seeds.
The full schedule and separate four-arm tables are in [PILOT.md](PILOT.md).

| Magnitude | Arm | Deviation PSNR dB | Deviation SSIM | Laplacian variance diagnostic |
|---|---|---:|---:|---:|
| 4 px | unregistered | 19.8435 ± 0.1795 | 0.6586 ± 0.0206 | 0.016830 ± 0.001860 |
| 4 px | ecc | 29.8217 ± 0.5192 | 0.9470 ± 0.0064 | 0.010559 ± 0.000462 |
| 4 px | feature | 30.0350 ± 0.5200 | 0.9490 ± 0.0062 | 0.010663 ± 0.000430 |
| 4 px | control | 31.9468 ± 1.7527 | 0.9535 ± 0.0152 | 0.005994 ± 0.002234 |
| 1° | unregistered | 19.8812 ± 0.0766 | 0.6871 ± 0.0025 | 0.015910 ± 0.000141 |
| 1° | ecc | 29.7371 ± 0.0338 | 0.9457 ± 0.0004 | 0.010466 ± 0.000016 |
| 1° | feature | 30.0655 ± 0.1101 | 0.9493 ± 0.0014 | 0.010503 ± 0.000037 |
| 1° | control | 32.1424 ± 0.0234 | 0.9571 ± 0.0000 | 0.007110 ± 0.000033 |

At the maximum magnitudes, corrections reduce deviation from the aligned fusion
on this sample. This is a bounded pilot observation, not a quality or robustness
verdict. The common-transform control retains nonzero deviation despite zero
relative misalignment. It is inverse-warped after fusion to share the original
coordinate frame; it includes two resamplings and any lack of geometric equivariance
of the fusion. It is not a pure blur-only subtraction or the same resampling count
as the unregistered arm. At zero magnitude the raw/control arms are exact matches
(PSNR infinity, SSIM 1); registration can still change the native bracket.

![Translation pilot at the first seed and maximum magnitude](figures/translation.png)

Reading: fixed input-selected texture/edge crops compare the four arms with the aligned blend.

![Rotation pilot at the first seed and maximum magnitude](figures/rotation.png)

Reading: the same crops and fixed seed show rotation corrections and the common-motion control.

Each crop is exactly 64×64 source and PNG pixels; only overviews are resized.
Figures are 160,881 and 159,153 bytes (total 320,034), below all limits.
The artifact audit checks every saved crop pixel against the underlying arrays,
PNG geometry/readability, identity results, input/source hashes and owned-file scope.

## Provenance and exact parameters

Registration execution HEAD 68914a67b12cec36fad872b6e9f3ebac38e502a5; dirty=true.
Fusion execution HEAD 74966c15b2cb7c8cf5102ac3be3e9ad9882aab57; dirty=true.
The generators were new at execution; exact source SHA-256 values are retained,
and their executed sources are now committed on this branch. No result was rerun
to obtain more flattering numbers. Input pin, filenames, order, hashes and frozen
crops are the original sample manifest; no benchmark pixels were acquired.

CPU: 13th Gen Intel(R) Core(TM) i9-13980HX; 32 logical CPUs; OpenCV one thread.
Python 3.12.3; OS Windows-11-10.0.26300-SP0.
Package pins: numpy 2.4.6, opencv-python-headless 4.14.0.94, scipy 1.17.1, scikit-image 0.26.0, matplotlib 3.11.2, pandas 3.1.1.
UTC registration 2026-11-06T17:48:21.080439+00:00; fusion 2026-11-06T17:55:40.555843+00:00.

Fusion parameters: cue exponents (1,1,1), sigma 0.2, epsilon 1e-12, eight levels,
population saturation scale 1, grayscale (0.298936,0.587043,0.114021), replicate
contrast border, symmetric binomial reduction [1,4,6,4,1]/16, author expansion,
clipped float32 display output. No parameter or resolution tuning after outputs.
ECC: identity initialisation, Euclidean/affine, cap 80, epsilon 1e-5, Gaussian 5.
SIFT: ratio 0.75, minimum six matches/four inliers; partial-affine RANSAC 2px,
2000 iterations, confidence 0.99, ten refinement iterations; explicit RNG seed.
SSIM: RGB channel mean, range 1, Gaussian sigma 1.5, window 11, population
covariance. PSNR range 1; infinity retained on exact matches. Laplacian variance:
4-neighbour grayscale Laplacian, reflect101, population variance after common crop.

Observed registration call time: 0.3972 ± 0.4043 seconds;
fusion-only call time: 0.9911 ± 0.2542 seconds over this fixed workload.
These are per-call pilot records with no warm-up exclusion, not controlled runtime
benchmarks. Full experiment definitions/parameters are also in results/m8/protocol.json;
per-call times, transforms and environment records are in registration.json/fusion.json.

## Regeneration, checks and remaining work

```sh
uv run python Evaluation/m8/pilot.py registration
uv run python Evaluation/m8/fusion_pilot.py
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

126 tests pass, including 16 direct synthetic alignment tests and stage-layer checks.
Known synthetic subpixel shifts and 0.5° rotations are recovered within the stated
0.5px endpoint tolerance. Failures return explicit statuses and identity fallbacks.
No proposal/archive, teammate data/metrics/experiments, validated fusion or M2 script
was modified. No dependency or system software was added. No PR was opened.

M8 remains partial: one sample, one method, no fusion-quality metric, and provisional
D2. The full study requires >=15 predeclared scenes/manifests, official MEF-SSIM,
baseline and robust SPD-MEF alongside Mertens, team confirmation of D2,
raw/registered/control partitions and fixed crops. This pilot does not meet CO5.
