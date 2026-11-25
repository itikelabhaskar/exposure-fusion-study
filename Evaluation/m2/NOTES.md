# Round-1 convention audit

Read before implementation: the local 2007 paper, §§3–4; the author repository at
`03e24695607550dce146ed58e2354a12c843eb99`; OpenCV 4.14.0 source (wheel
`opencv-python-headless==4.14.0.94`). No third-party implementation is vendored.
The sample is the author's four-image `house` sequence, not a benchmark dataset.

## Sources and notation

- **P**: [paper citation](../../Project%20Report/report/report.tex),
  §3.1 (cues), §3.2 (normalisation and pyramids), §4 (demonstrations and timing).
- **A**: [pinned author source](https://github.com/Mericam/exposure-fusion/tree/03e24695607550dce146ed58e2354a12c843eb99).
  All A line numbers below refer to that commit under `external/exposure-fusion/`.
- **O**: [OpenCV 4.14.0 merge.cpp](https://github.com/opencv/opencv/blob/4.14.0/modules/photo/src/merge.cpp).
  Other O files are at that same tag. Local source snapshots are ignored under
  `external/opencv-4.14.0/`. They are audit inputs, not dependencies of our method.

## Convention table

| Item | Author code and source | Relationship to paper | OpenCV 4.14.0 and source | Reproduction choice |
|---|---|---|---|---|
| Input layout / scale | Double RGB H×W×3×K; `load_images.m:59–80` divides decoded bytes by 255; JPEG first, PPM fallback, no linearisation. | §4 uses JPEG with unknown response/gamma; exact layout and decoder unspecified. | `merge.cpp:193–214` converts all input types to float32 with unconditional /255; uses **RGB2GRAY**, even though ordinary OpenCV I/O is BGR. | Package boundary is float32 RGB K×H×W×3. Reproduction scripts alone load BGR and convert to RGB. Wrapper feeds RGB ×255 as float32; no second colour conversion. |
| Contrast filter | Absolute four-neighbour Laplacian [0 1 0;1 −4 1;0 1 0], `exposure_fusion.m:104–112`. | Matches §3.1; stencil unspecified in text. | `merge.cpp:216–217`: default ksize=1 Laplacian; `imgproc.hpp:1861–1890` documents that stencil. | Same stencil. |
| Contrast border | Replicate, `exposure_fusion.m:111`. | Unspecified. | Reflect101 via default Laplacian border, `imgproc.hpp:1888–1890`, `core/base.hpp:341`. | Replicate by default; reflect101 selectable. |
| Grayscale | Runtime `rgb2gray` on double RGB, `exposure_fusion.m:110`; driver records its response to the three RGB basis vectors. | Grayscale conversion unspecified in §3.1. | Float32 RGB coefficients (0.299,0.587,0.114): `color_rgb.simd.hpp:662–677`, `color.simd_helpers.hpp:10–12`. | Explicit coefficient tuple, author-runtime coefficients for primary comparison; library tuple for second check. |
| Saturation | sqrt(sum((channel−mean)^2)/3), population SD, `exposure_fusion.m:115–125`. | Matches standard deviation in §3.1; population/sample choice unspecified. | sqrt(sum deviations²), **no /3**, `merge.cpp:219–231` (sqrt(3) times author cue). | Population SD; scale configurable. Constant factor cancels normalisation except epsilon-dominated pixels. |
| Well-exposedness | σ=0.2; exp(−0.5(channel−0.5)²/σ²) multiplied across RGB, `exposure_fusion.m:128–136`. | Matches §3.1. | Same σ via denominator 0.08, channel product, `merge.cpp:233–240`. | σ=0.2 explicit and configurable. |
| Cue exponents | Default example [1 1 1], `example.m:37`; exponent >0 enables a cue, otherwise skipped, `exposure_fusion.m:62–74`. | §3.1 says zero disables; §4 mostly uses (1,1,1). Negative exponents not specified. | Pow on every cue, `merge.cpp:242–250`; public factory default is **(1,1,0)**, `photo.hpp:664–669`. | Defaults (1,1,1); zero skips; reject negative/nonfinite values rather than silently treating negatives as disabled. Wrapper passes all exponents explicitly. |
| Epsilon / normalisation | Add 1e−12 to **each product**, then divide by sum over K, `exposure_fusion.m:76–78`. | §3.2 normalises; zero guard unspecified. | Same placement in float32, `merge.cpp:250–263`. | 1e−12, explicit; float64 accumulation, cast results to float32. |
| Pyramid kernel | Separable [1,4,6,4,1]/16, `pyramid_filter.m:27–34`. | §3.2 cites a pyramid; coefficients not specified. Matches PLAN M2. | Same binomial kernel; `imgproc.hpp:3184–3236`, `pyramids.cpp:891–1000`. | Implement separable filtering ourselves; never call pyrDown/pyrUp in the method. |
| Pyramid depth | **Total levels** floor(log2(min(H,W))), including finest and residual: `gaussian_pyramid.m:38–54`, `laplacian_pyramid.m:44–64`. | Exact rule unspecified; §4.1 discusses height limits and low-frequency brightness artifacts. | floor(log2(min(H,W))) **reductions**, hence one more total level, `merge.cpp:257–267`. | Author total-level rule by default; depth explicit; for min dimension 1 use one level (author's empty-pyramid edge case is undefined). OpenCV profile uses one extra level. |
| Reduction / border | Horizontal then vertical symmetric imfilter, then indices 1:2:end (zero-based even samples), ceil dimension/2, `downsample.m:40–51`. Symmetric duplicates boundary samples. | Filter phase, rounding and border unspecified. | pyrDown with reflect101 (boundary sample excluded), ceil/2, `merge.cpp:266–267`, `imgproc.hpp:3184–3216`, `base.hpp:341`. | Symmetric by default; reflect101 and replicate selectable. |
| Expansion / border | Replicate-pad coarse image by one; zero insertion ×4; horizontal/vertical filtering with default zero padding; crop two pixels and odd-size correction, `upsample.m:41–56`. | Unspecified. This is **not** symmetric reflection of the zero-inserted image. | pyrUp, reflect101 interpolation, native double-size expansion then requested odd-size handling, `merge.cpp:269–272,291–294`, `pyramids.cpp:1040–1230,1464–1498`. | Separate author and OpenCV expansion modes; coarse replicate padding is retained for author mode. Odd/even dimensions tested. |
| Blend / collapse | Gaussian normalised-weight pyramid × Laplacian image pyramid, sum over images and reconstruct, `exposure_fusion.m:80–98`, `reconstruct_laplacian_pyramid.m:45–53`. | Matches §3.2. | Same structure, `merge.cpp:263–297`. | Independent pure pyramid and fusion functions; float64 internal arithmetic. |
| Output clipping | No clipping in fusion/reconstruction, `exposure_fusion.m:97–98`, `reconstruct_laplacian_pyramid.m:47–53`; example only displays with imshow. | LDR display goal; clipping unspecified. | No clipping, `merge.cpp:291–297`. | Public fusion defaults to clipped float32 RGB [0,1] per repository contract. Explicit `clip=False` returns raw reconstruction for numerical validation. Compare raw to raw; PNGs are display-clipped, never used as numerical reference. |

## Implementation and validation policy

Pyramid modes and border choices are fixed by these sources before sample results exist.
There is no optimisation against PSNR. PSNR here means **implementation agreement**
against a concrete reference array with data_range=1, not a no-reference MEF quality
score. Round-2 quality evaluation remains the metrics owner's work.

The driver calls the authors' original fusion function unchanged. Because its cue
helpers are private subfunctions, our driver evaluates the documented formulas for
export, and also reconstructs from those exported weights with the original pyramid
helpers; it must agree with the original fusion output before any comparison is trusted.
Decoded RGB bytes are exported losslessly too: compare both ordinary Python decoding
and exactly the runtime's bytes to separate JPEG-decoder differences from algorithm error.
Runtime grayscale coefficients are recorded; no assumption about MATLAB/Octave equivalence
is used as evidence of execution.

The seam, cue and depth figures are demonstrations on the supplied sample, not pixelwise
reconstructions of the paper's published figure panels. No other images are downloaded.
Timing measures uncached end-to-end fusion and (separately) cached image-pyramid init and
update as described in paper Table 1. Repeats follow a warm-up; no GPU comparisons or
hardware-normalised speedup claims are made.

## Source snapshot hashes (SHA-256)

- `base.hpp`: `fabf426229e7acb4e3eca682d8dbcb11146da8e7691a62a7dd40b32c55b6ebf6`
- `color.simd_helpers.hpp`: `1888f75db0b5e64a9e0483b950fb3d232cfc5572f70a7b981c4ccf573a4af940`
- `color_rgb.simd.hpp`: `99fd6213413232ea68af7c1340f92460b8df4472840b9fad3322b4393169ce90`
- `imgproc.hpp`: `6b1fb2db6daa6db0298160c029f6246b43808a81243bab00cd4ee01f08d3d3b0`
- `merge.cpp`: `061d7e70b6dff7d04f3e97b950289a3a1aaaf252e8f9d4fce9b7f27b934d7ff4`
- `photo.hpp`: `065317df350d13ec1eddb3e153a2836b2ac0d554eb5ff5a564f2224e0d26c945`
- `pyramids.cpp`: `794c0f28dd2ac8cd7ca750280ad5eba88fb8c40960289ae69434a9681b591f79`

The default grayscale tuple is the documented Octave 11.3.0 response
(0.298936, 0.587043, 0.114021), sourced from
[`rgb2gray.m:61–63`](https://github.com/gnu-octave/octave/blob/release-11-3-0/scripts/image/rgb2gray.m#L61-L63).
Primary comparisons override it with the driver's recorded RGB basis response,
separately for MATLAB and Octave. Public pyramid arrays preserve floating
input dtype; the fusion builder uses double work arrays and casts final images to single.

## OpenCV scalar-arithmetic evidence

OpenCV mean /=3 uses convertTo with scale 1/3, not an elementwise float32 division:
[`core/operations.hpp:312`](https://github.com/opencv/opencv/blob/4.14.0/modules/core/include/opencv2/core/operations.hpp#L312).
Scalar division of expressions is folded into reciprocal scaling:
[`matrix_expressions.cpp:893–927,1330–1335`](https://github.com/opencv/opencv/blob/4.14.0/modules/core/src/matrix_expressions.cpp#L893-L927).
The scale is narrowed to the working type:
[`convert_scale.simd.hpp:212–219`](https://github.com/opencv/opencv/blob/4.14.0/modules/core/src/convert_scale.simd.hpp#L212-L219),
with the float32→float32 entry using float coefficients. Consequently equal RGB
channels can acquire a nonzero float32 saturation after the rounded mean multiply.
The comparison script traces these operations in an explicitly labelled diagnostic
and feeds those weights into our independent pyramids. It does not change the
package defaults or claim to execute the author code. See REPORT.md for measured evidence.

- `operations.hpp`: `74dc4b7536f4e56ff3a5013b227beec09bb4e910e39472ff49dc7dd9e5b4c654`
- `matrix_expressions.cpp`: `b4f594e304513d6b45e1ff3ebf235b46f54c6ece79a83fde210fa3617f2fcffa`
- `convert_scale.simd.hpp`: `49b62b18c0e85a682fa76951cdc8b99506a8e390585cc4dad09795f1c2607a3a`

## Author-reference precision experiment (2026-11-06)

The public code already computes cues/products/denominators in float64, then casts
weights to float32. The controlled experiment keeps the same decoded RGB bytes and
compares their exact double /255 representation with their required float32 package
boundary representation. It also promotes the already rounded input back to double
to separate input quantisation from working arithmetic. All fused results below are
raw, with the final float32 output cast retained.

| Experimental path | Weight max abs | Weight PSNR dB | Fused max abs | Fused PSNR dB |
|---|---:|---:|---:|---:|
| public_float32_input_and_output_weights | 0.454385360 | 64.862 | 0.00216547386 | 107.376 |
| rounded_input_promoted_to_double_double_weights | 0.454385348 | 64.862 | 0.00216547386 | 107.376 |
| exact_runtime_double_input_double_weights | 6.09559812e-7 | 183.470 | 5.96883303e-8 | 157.269 |
| rounded_images_exact_double_weights | 6.09559812e-7 | 183.470 | 9.74931740e-8 | 153.885 |

Input rounding alone is max 2.96854505e-8. Exact
double-input contrast differs from Octave by at most 6.66133815e−16; saturation and
exposedness are exact in this run. The remaining 6.09559812e−7 maximum weight
difference is an amplified last-bit contrast/order-of-operations difference, not a
changed cue formula. Fused agreement is limited by the deliberate final float32 cast.

The suspected **all-exposures-near-zero contrast** explanation is not general:
1,419/376,000 spatial pixels exceed 1e−6 maximum weight difference (50 exceed 1e−3),
but only one of those 1,419 has max contrast across all four exposures ≤1e−6.
1,009 have at least one near-zero contrast. Differences span all 4×4 spatial tiles,
not a single area; the exact counts and largest eight locations are in comparison.json.
Only 10 affected pixels have sum(CSE) below the total epsilon floor 4e−12.
Most small differences therefore are not literal near-0/0 normalisation.

At (y=29,x=236), the third exposure's reference contrast is exactly zero but input
rounding produces 1.74952448e−8. Its weight changes from 0.000799726 to 0.455185086;
the maximum weight difference is 0.454385360. Other exposures still have contrast
up to 0.00392156863. The controlled exact-double path removes this error; simply
promoting already rounded inputs does not. This confirms input-representation
sensitivity in the nonlinear normalisation and rules out the narrower all-flat claim.

**Decision:** keep the package's float32 RGB boundary, existing float64 accumulation,
1e−12 epsilon and defaults. They satisfy the repository contract and the native-input
fused agreement target (107.376 dB). Exact double work arrays are a labelled diagnostic
in the reproduction script, not an alternative default or a parameter tuned to fit.
The core helpers and independent pyramids are reused; no third-party code is copied.

## Decoder decomposition (2026-11-06)

The same original file hashes produce different decoded RGB8 values in OpenCV and
Octave imread. Compare integer bytes before /255 rounding: global PSNR 46.332874 dB,
max 69, MAE 0.492157 bytes. Blue has the largest RMSE (1.692157 bytes), then red
(1.162771), green (0.568409). Differences are widespread; the top-20%-gradient mask
carries 30.0405% of squared input error, and the 8px border carries only 3.8305%.
This establishes changed decoder output; it does not identify an untested codec option.

With A=F(runtime input)-author, D=F(Python input)-F(runtime input), and E=A+D,
MSE(E)=MSE(A)+MSE(D)+2mean(A*D). The measured values are
1.829667352e-11 + 7.764034341e-5 - 6.185351482e-10 = 7.763974317e-5.
Algorithm-only PSNR is 107.376279 dB; decoder propagation 41.099126 dB; total
41.099159 dB. The MSE identity residual is zero. We do not add/subtract PSNRs or
mislabel the slightly >100% decoder term without its negative cross term.
The full report gives per-channel, spatial-grid and fixed-crop numbers.

## MATLAB and Octave execution (2026-11-06)

Both native author references were regenerated in this session with one command:
`uv run python Evaluation/m2/compare_reference.py --run-octave --run-matlab`.
MATLAB 26.2.0.3433840 (R2026b) Update 1 / Image Processing Toolbox 26.2 and
Octave 11.3.0 / image 2.20.0 both pass the export reconstruction check exactly.
Release/toolbox/function metadata and fresh driver/MAT hashes replace the stale
availability record automatically. No reference code or default precision changed.

MATLAB runtime-input and Python end-to-end fusion both agree at 97.721139 dB;
Octave runtime-input fusion is 107.376279 dB, but Python end-to-end is 41.099159 dB.
MATLAB and Python decoded RGB8 bytes match in all 4,512,000 channel values (max 0).
The normalised float input agreement is 161.522087 dB, solely representation rounding.
Octave decoded RGB differs at 46.332874 dB (max 69 bytes); its propagated decoder
fusion error is 41.099126 dB. Thus the approximately 41 dB gap comes from Octave JPEG
decoding on this sample, not a general failure to reproduce the fusion algorithm.
The precise codec/upsampling option causing the decoder difference was not isolated.

The controlled exact-double path also improves MATLAB weights from 58.280 dB to
173.216 dB, and fused agreement from 97.721 dB to 157.284 dB. Large sparse default
weight differences are reported (max 0.746490061); the fused target still passes.
Only 7 of 1,448 affected MATLAB spatial pixels have all contrasts <=1e-6, so the
narrow all-exposures-flat hypothesis is not general there either. Defaults stay fixed.

Direct native MATLAB/Octave comparisons include both their decoded inputs and
recorded grayscale conventions. They are not common-input algorithm errors. The
per-runtime decoder decomposition holds each runtime's coefficients fixed; MATLAB
has D=0 and zero cross term, while the Octave decoder term dominates its total gap.
All numerical tables and runtime-specific intermediates are retained in REPORT.md
and ignored comparison JSON/CSV/NPZ files. Round 2 remains a separate future task.
