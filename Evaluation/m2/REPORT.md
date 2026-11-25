# Round-1 reproduction and validation report

> **Historical (round 1, 2026-11-06).** Superseded by `Evaluation/validation/REPORT.md`, which validates all 100 MEFB pairs (CO2 met). Statements below that the 100-pair validation is still open describe the state at the time.

Date: 2026-11-06. Scope: PROTOCOL.md M2 and task updates 1–3; author sample only.

## For teammates: what this means

We rebuilt the first paper’s exposure-blending method in Python.
On the authors’ four-photo example, we checked it against their own code.
The results are extremely close: about 98 dB with MATLAB and 107 dB with Octave.
These numbers measure agreement with that code, not picture quality.
Python and MATLAB read the same photo bytes; Octave reads slightly different bytes.
That reading difference explains Octave’s much larger end-to-end difference.
Deeper blending makes one fixed bright crop brighter and loses some bright detail.
That is an observation on this example; it needs testing on more scenes.
The full 100-pair validation still waits for the team’s data handoff.

## Summary

Round 1 is complete in MATLAB R2026b/toolbox 26.2 and Octave 11.3.0/image 2.20.0.
Runtime-input fusion agrees at 97.721 dB in MATLAB and 107.376 dB in Octave.
MATLAB and Python decode identical RGB8 bytes; float normalisation differs at 161.522 dB.
End-to-end fusion is 97.721 dB against MATLAB, versus 41.099 dB against Octave.
The approximately 41 dB gap comes from Octave JPEG decoding on this sample.
Controlled double-input experiments explain the remaining precision-sensitive weights.
No default precision, epsilon, crop or method parameter was tuned to hide a difference.
108 tests pass; the three generated figures and repeated timing table are retained.
The 100-pair round-2 benchmark remains open and was not started.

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

## Numerical agreement by runtime

Raw, unclipped arrays, data_range=1; PSNR is implementation agreement, not MEF quality.
Both native references were regenerated by the combined command in this session.

| Comparison | MATLAB max abs | MATLAB PSNR dB | Octave max abs | Octave PSNR dB |
|---|---:|---:|---:|---:|
| Our fusion on runtime-decoded RGB vs author | 3.816864061e-3 | 97.721139 | 2.165473863e-3 | 107.376279 |
| Python normalised input vs runtime input | 2.968545054e-8 | 161.522087 | 2.705882459e-1 | 46.332874 |
| Python JPEG end-to-end fusion vs author | 3.816864061e-3 | 97.721139 | 4.176316983e-1 | 41.099159 |

The >=60 dB fused agreement target is met in both runtimes. Maximum differences
are retained: sparse precision-sensitive weights explain the remaining native-input
residuals, as the controlled double experiments below show.

| Cue / weight | Exposure | MATLAB max abs | MATLAB PSNR dB | Octave max abs | Octave PSNR dB |
|---|---|---:|---:|---:|---:|
| contrast | A.jpg | 1.225498205e-7 | 166.919 | 1.403213501e-7 | 167.041 |
| contrast | B.jpg | 1.353556640e-7 | 159.803 | 1.244868564e-7 | 159.844 |
| contrast | C.jpg | 1.375025267e-7 | 160.560 | 1.084574084e-7 | 160.430 |
| contrast | D.jpg | 1.025709880e-7 | 162.678 | 1.026330985e-7 | 162.579 |
| saturation | A.jpg | 1.395990053e-8 | 183.548 | 1.395990053e-8 | 183.136 |
| saturation | B.jpg | 1.553475877e-8 | 173.426 | 2.039723973e-8 | 173.356 |
| saturation | C.jpg | 2.058055690e-8 | 166.824 | 2.398381149e-8 | 166.791 |
| saturation | D.jpg | 2.469992505e-8 | 168.077 | 2.469992505e-8 | 168.029 |
| exposedness | A.jpg | 1.494928593e-7 | 158.559 | 1.508809599e-7 | 158.599 |
| exposedness | B.jpg | 1.508809602e-7 | 151.979 | 1.513352726e-7 | 152.011 |
| exposedness | C.jpg | 1.508809602e-7 | 149.388 | 1.508809599e-7 | 149.418 |
| exposedness | D.jpg | 1.513352726e-7 | 153.599 | 1.508809599e-7 | 153.676 |
| weights | A.jpg | 2.488318458e-1 | 63.276 | 2.469257918e-1 | 67.001 |
| weights | B.jpg | 7.364683438e-1 | 55.306 | 3.357161905e-1 | 63.490 |
| weights | C.jpg | 7.464900613e-1 | 57.083 | 4.543853598e-1 | 62.067 |
| weights | D.jpg | 2.488318458e-1 | 62.448 | 1.119053934e-1 | 74.304 |

Native MATLAB versus native Octave (each retains its own decoder and grayscale
coefficients; these are not common-input algorithm errors):

| Native array | Max absolute difference | PSNR dB |
|---|---:|---:|
| decoded_rgb | 2.705882353e-1 | 46.332874 |
| contrast | 7.866544882e-2 | 50.425156 |
| saturation | 1.523373101e-1 | 48.228644 |
| exposedness | 5.517163120e-1 | 41.963569 |
| weights | 9.999999868e-1 | 21.737228 |
| fused | 4.176358870e-1 | 41.098892 |

OpenCV checks use the same Python-decoded sample; the source-based author profile
uses the documented Octave grayscale tuple. Each primary reference comparison above
uses the recorded coefficients for that runtime.

| OpenCV check | Max absolute difference | PSNR dB |
|---|---:|---:|
| Author conventions vs OpenCV | 1.437839270e-1 | 26.324669 |
| OpenCV conventions vs OpenCV | 1.187292337e-1 | 59.475884 |
| Independent pyramids + library-arithmetic weights vs OpenCV | 4.768371582e-7 | 143.384961 |

## Controlled precision experiment

Public package inputs and returned weights remain float32; their internal cue, product
and denominator arithmetic is already float64. The experiment changes one boundary at
a time on the same runtime-decoded RGB bytes. Every fused result retains the final
float32 cast; all comparisons are raw and unclipped.

### octave

| Input / returned-weight policy | Weight max abs | Weight PSNR dB | Fused max abs | Fused PSNR dB |
|---|---:|---:|---:|---:|
| public_float32_input_and_output_weights | 4.543853598e-1 | 64.862 | 2.165473863e-3 | 107.376 |
| rounded_input_promoted_to_double_double_weights | 4.543853481e-1 | 64.862 | 2.165473863e-3 | 107.376 |
| exact_runtime_double_input_double_weights | 6.095598120e-7 | 183.470 | 5.968833028e-8 | 157.269 |
| rounded_images_exact_double_weights | 6.095598120e-7 | 183.470 | 9.749317398e-8 | 153.885 |

Input rounding is max 2.968545054e-8 (PSNR 161.524 dB). Promoting already rounded inputs does not repair it.
Exact-double contrast differs by at most 6.661338148e-16; saturation/exposedness have max differences 0.000000000e+0 / 0.000000000e+0.
The remaining exact-double weight difference is amplified last-bit contrast arithmetic;
the fused result is within final float32 output precision.

1419 / 376000 spatial pixels exceed 1e−6 maximum weight difference; 50 exceed 1e−3.
Only 1 of those 1419 has **all** exposure contrasts ≤1e−6, out of 28 such locations.
1009 affected pixels have at least one near-zero contrast. The all-exposures-flat
hypothesis is therefore ruled out as a general cause. The broader input-representation
sensitivity is confirmed by the controlled double experiment.

Affected-pixel counts in the fixed 4×4 grid (top to bottom, left to right):

| Row | Column 1 | Column 2 | Column 3 | Column 4 |
|---|---:|---:|---:|---:|
| 1 | 84 | 74 | 52 | 61 |
| 2 | 59 | 65 | 100 | 72 |
| 3 | 76 | 144 | 94 | 81 |
| 4 | 150 | 89 | 161 | 57 |

| Sum of reference CSE products (epsilon excluded) | All pixels | Affected pixels |
|---|---:|---:|
| [0.000000000e+0, 4.000000000e-12) | 2767 | 10 |
| [4.000000000e-12, 4.000000000e-11) | 5 | 0 |
| [4.000000000e-11, 4.000000000e-10) | 61 | 0 |
| [4.000000000e-10, 4.000000000e-9) | 142 | 3 |
| [4.000000000e-9, 4.000000000e-8) | 702 | 16 |
| [4.000000000e-8, ∞) | 372323 | 1390 |

Most small differences are outside the literal epsilon-dominated regime; changing the
epsilon or declaring every exposure flat would misdescribe the evidence.

Largest weight disagreement is at (y=29,x=236): max 0.454385360.
Reference contrasts: 3.921568627e-3, 4.246666667e-5, 0.000000000e+0, 3.921568627e-3.
Rounded-input contrasts: 3.921568859e-3, 4.246666414e-5, 1.749524481e-8, 3.921568394e-3.
Reference weights: 0.542993596, 0.455406953, 0.000799726, 0.000799726.
Rounded-input weights: 0.296067804, 0.248311073, 0.455185086, 0.000436051.
Exact-double weights: 0.542993596, 0.455406953, 0.000799726, 0.000799726.
At this largest-error pixel, the reference contrasts are not all near zero.
The displayed contrast and weight vectors explain this local precision sensitivity;
it is distinct from the all-near-zero category counted above.
All eight largest locations and full weight vectors are retained in comparison.json.

### matlab

| Input / returned-weight policy | Weight max abs | Weight PSNR dB | Fused max abs | Fused PSNR dB |
|---|---:|---:|---:|---:|
| public_float32_input_and_output_weights | 7.464900613e-1 | 58.280 | 3.816864061e-3 | 97.721 |
| rounded_input_promoted_to_double_double_weights | 7.464900439e-1 | 58.280 | 3.816864061e-3 | 97.721 |
| exact_runtime_double_input_double_weights | 1.284482615e-6 | 173.216 | 5.976449735e-8 | 157.284 |
| rounded_images_exact_double_weights | 1.284482615e-6 | 173.216 | 9.801582346e-8 | 153.907 |

Input rounding is max 2.968545054e-8 (PSNR 161.522 dB). Promoting already rounded inputs does not repair it.
Exact-double contrast differs by at most 6.661338148e-16; saturation/exposedness have max differences 0.000000000e+0 / 3.330669074e-16.
The remaining exact-double weight difference is amplified last-bit contrast arithmetic;
the fused result is within final float32 output precision.

1448 / 376000 spatial pixels exceed 1e−6 maximum weight difference; 107 exceed 1e−3.
Only 7 of those 1448 has **all** exposure contrasts ≤1e−6, out of 59 such locations.
1100 affected pixels have at least one near-zero contrast. The all-exposures-flat
hypothesis is therefore ruled out as a general cause. The broader input-representation
sensitivity is confirmed by the controlled double experiment.

Affected-pixel counts in the fixed 4×4 grid (top to bottom, left to right):

| Row | Column 1 | Column 2 | Column 3 | Column 4 |
|---|---:|---:|---:|---:|
| 1 | 72 | 97 | 58 | 70 |
| 2 | 56 | 82 | 71 | 105 |
| 3 | 62 | 148 | 92 | 89 |
| 4 | 159 | 91 | 131 | 65 |

| Sum of reference CSE products (epsilon excluded) | All pixels | Affected pixels |
|---|---:|---:|
| [0.000000000e+0, 4.000000000e-12) | 3439 | 24 |
| [4.000000000e-12, 4.000000000e-11) | 0 | 0 |
| [4.000000000e-11, 4.000000000e-10) | 32 | 0 |
| [4.000000000e-10, 4.000000000e-9) | 128 | 2 |
| [4.000000000e-9, 4.000000000e-8) | 742 | 22 |
| [4.000000000e-8, ∞) | 371659 | 1400 |

Most small differences are outside the literal epsilon-dominated regime; changing the
epsilon or declaring every exposure flat would misdescribe the evidence.

Largest weight disagreement is at (y=302,x=563): max 0.746490061.
Reference contrasts: 0.000000000e+0, 2.775557562e-17, 0.000000000e+0, 0.000000000e+0.
Rounded-input contrasts: 0.000000000e+0, 4.247609486e-10, 1.749524692e-8, 0.000000000e+0.
Reference weights: 0.250000000, 0.250000000, 0.250000000, 0.250000000.
Rounded-input weights: 0.001168154, 0.001173648, 0.996490061, 0.001168154.
Exact-double weights: 0.250000000, 0.250000000, 0.250000000, 0.250000000.
This largest-error pixel has near-zero reference contrast in all exposures.
The displayed rounded contrast vector changes 2 entries and strongly
redistributes weights. This local case belongs to the 7 all-near-zero cases among
1448 affected pixels; the aggregate result still shows they are uncommon.
All eight largest locations and full weight vectors are retained in comparison.json.

**Decision:** retain the float32 RGB package boundary and existing float64 accumulation,
the source epsilon and defaults. Exact double work arrays remain a clearly labelled
reproduction diagnostic; they do not become the default or alter the paper's method.

## Decoder error and its propagated effect

Decoded **uint8** values are compared before /255 or float32 conversion, with signed
Python-minus-runtime subtraction. Spatial masks use a fixed 4×4 grid, an 8px border,
the previously frozen input crops, and the upper-middle input's sigma-2 gradient at or
above its 80th percentile. These are diagnostic partitions, not quality rankings.

**Finding:** the approximately 41 dB end-to-end gap comes from Octave JPEG decoding
on this sample, not a general disagreement between our fusion and the authors.
MATLAB and Python decode exactly the same RGB8 values; Octave decodes different values.
The floating normalised-input PSNR near 161.5 dB for MATLAB is float32 representation
rounding, not a nonzero JPEG byte error.

### octave

Decoded-byte PSNR is 46.332874 dB; MAE 0.492157 bytes, RMSE 1.229976 bytes, max 69 bytes.
1156248 / 4512000 channel values differ (25.626%).

| Channel | Signed mean bytes | MAE bytes | RMSE bytes | Max abs bytes | PSNR dB |
|---|---:|---:|---:|---:|---:|
| R | -0.006889 | 0.474114 | 1.162771 | 35 | 46.821 |
| G | -0.000559 | 0.242912 | 0.568409 | 11 | 53.038 |
| B | 0.017257 | 0.759446 | 1.692157 | 69 | 43.562 |
Absolute-byte p50/p90/p99/p99.9/max = 0 / 2 / 5 / 11 / 69.
Differences reach 328978 / 376,000 spatial locations in at least one exposure,
and 616136 / 1,504,000 exposure-pixels differ in at least one channel.
The 8px border covers 5.260% of the image and carries 3.830% of squared input error.
The higher-gradient 20.000% carries 30.041%; differences are widespread and not confined to borders.

Input squared-error shares (%) in the fixed 4×4 grid:

| Row | Column 1 | Column 2 | Column 3 | Column 4 |
|---|---:|---:|---:|---:|
| 1 | 9.726 | 3.047 | 4.047 | 7.464 |
| 2 | 12.902 | 4.668 | 4.318 | 6.785 |
| 3 | 6.735 | 8.554 | 3.723 | 5.053 |
| 4 | 9.237 | 6.757 | 3.948 | 3.036 |

| Previously fixed crop | MAE bytes | RMSE bytes | Input squared-error share % |
|---|---:|---:|---:|
| highlight | 0.532267 | 1.280503 | 1.181 |
| shadow | 0.746195 | 1.900729 | 2.601 |
| texture | 0.420186 | 1.027425 | 0.760 |
| static_boundary | 0.505920 | 1.125570 | 0.912 |

Hold the runtime-specific grayscale coefficients and method parameters fixed. Let
A=F(runtime bytes)−author, D=F(Python bytes)−F(runtime bytes), E=A+D. Then
**MSE(E)=MSE(A)+MSE(D)+2mean(A·D)**; PSNRs are not additive.

| Term | MSE / cross contribution | Fraction of total MSE (%) |
|---|---:|---:|
| Numeric / input-precision residual A | 1.829667352e-11 | 0.000023566 |
| Decoder propagated through fixed method D | 7.764034341e-5 | 100.000773107 |
| Cross term | -6.185351482e-10 | -0.000796673 |
| Total E | 7.763974317e-5 | 100 |

Algorithm-only agreement is 107.376279 dB; decoder propagation alone is 41.099126 dB;
end-to-end agreement is 41.099159 dB. MSE identity residual: 0.000000000e+0.
The slightly over-100% decoder term is balanced by its negative cross term. Almost
all of the Octave end-to-end gap is due to its different decoded RGB values. This
identifies the decoder-output cause without claiming a particular untested codec option.

### matlab

Decoded-byte PSNR is inf dB; MAE 0.000000 bytes, RMSE 0.000000 bytes, max 0 bytes.
0 / 4512000 channel values differ (0.000%).

| Channel | Signed mean bytes | MAE bytes | RMSE bytes | Max abs bytes | PSNR dB |
|---|---:|---:|---:|---:|---:|
| R | 0.000000 | 0.000000 | 0.000000 | 0 | inf |
| G | 0.000000 | 0.000000 | 0.000000 | 0 | inf |
| B | 0.000000 | 0.000000 | 0.000000 | 0 | inf |
All four decoded images match Python byte for byte. Every channel, exposure,
fixed crop and spatial tile has zero decoded-byte error. The normalised float-array
agreement is 161.522087 dB because the package boundary is float32.
There is no propagated decoder error (D=0); native-input and end-to-end fusion
therefore have the identical 97.721139 dB agreement with the author.

Hold the runtime-specific grayscale coefficients and method parameters fixed. Let
A=F(runtime bytes)−author, D=F(Python bytes)−F(runtime bytes), E=A+D. Then
**MSE(E)=MSE(A)+MSE(D)+2mean(A·D)**; PSNRs are not additive.

| Term | MSE / cross contribution | Fraction of total MSE (%) |
|---|---:|---:|
| Numeric / input-precision residual A | 1.689997771e-10 | 100.000000000 |
| Decoder propagated through fixed method D | 0.000000000e+0 | 0.000000000 |
| Cross term | 0.000000000e+0 | 0.000000000 |
| Total E | 1.689997771e-10 | 100 |

Algorithm-only agreement is 97.721139 dB; decoder propagation alone is inf dB;
end-to-end agreement is 97.721139 dB. MSE identity residual: 0.000000000e+0.

## Explaining the OpenCV difference

The first table row uses our source-based author profile, not an executed author
function. Different depth and boundary conventions explain its 26.325 dB difference
from OpenCV. The following changes were specified from source before outputs existed:

| Cumulative change from author profile toward OpenCV | Max absolute difference | PSNR (dB) |
|---|---:|---:|
| grayscale | 0.143784523 | 26.325 |
| contrast border | 0.143692732 | 26.332 |
| saturation scale | 0.143687844 | 26.332 |
| total levels | 0.130246162 | 39.534 |
| reduction border | 0.118647695 | 45.105 |
| expansion border | 0.118729234 | 59.476 |

Matching the documented conventions alone leaves a sparse but significant maximum
error, 0.118729234 (RMSE 0.001062199, PSNR 59.476 dB). This is reported, not rounded
up to the author target of 60 dB. The independent author comparison now exceeds that target.

The source's mean /=3 is a reciprocal scaling through convertTo; its scale is narrowed
to float32. Our population deviation accumulates in float64. At pixel (y=108,x=430),
the first exposure has identical RGB channels (0.643137276,0.643137276,0.643137276).
Its true population saturation is zero; the source-backed float32 trace gives
1.0323827e−7. In combination with the 1e−12 product guard, its normalised weight
changes from 0.00155119 to 0.93323696. Of 3,647 pixels whose largest weight difference
exceeds 0.01, 3,490 have a float32 saturation residual on an achromatic input.
Gray/Laplacian rounding and initial /255 scaling also contribute tiny cue differences.

As an isolation experiment, the comparison script traces the source's float32 cue and
normalisation operations, then uses those weights with **our independent pyramids**.
Agreement becomes max 4.76837158e−7, RMSE 6.77254597e−8, PSNR 143.385 dB. This
explains the residual at numerical precision on this machine without modifying the
primary float64 implementation or selecting parameters against the result. The trace
is labelled as a diagnostic and is never used as the package method. Scalar-operation
source lines and snapshot hashes are recorded in [NOTES.md](NOTES.md).

## Demonstrations and fixed crops

![Plain, blurred-weight and pyramid blending](figures/seams.png)

Reading: changing only the blending strategy exposes rapid weight transitions at the fixed edge/texture crops and the effect of σ=16 Gaussian weight smoothing.

![Cue contributions](figures/cues.png)

Reading: each cue alone and their product use identical pyramids, so the different brightness/color allocations are caused by cue selection.

![Total pyramid depth](figures/depth.png)

Reading: one level reduces to per-pixel blending; more levels change coarse brightness allocation as well as local transitions, including the 8→9-level change.

These reproduce the paper's types of demonstration on the supplied sample; they do
not claim to regenerate every published panel, nor the unavailable scenes. Gaussian
weight σ=16 pixels and total depths [1,3,5,8,9] are fixed in the generator. The default
sample depth is eight. The extra ninth level changes depth alone; it is not the
OpenCV profile, whose boundary handling also differs.

Crops were frozen from inputs before the first sample fusion. The third exposure
(C.jpg) is scanned on a 64px grid with stride 32. Select maximum mean for highlights,
minimum mean at least 0.03 for shadows, maximum variance for texture, and maximum
sigma-2 smoothed gradient for a static edge; origins are distinct and ties row-major.
These labels name reproducible input criteria, not independently annotated content.
The scene is static, so there is no moving-boundary evidence or deghosting claim.

| Crop (zero-based, half-open extent) | x | y | Size |
|---|---:|---:|---:|
| highlight | 512 | 32 | 64 × 64 |
| shadow | 0 | 160 | 64 × 64 |
| texture | 416 | 416 | 64 × 64 |
| static_boundary | 416 | 384 | 64 × 64 |

Every 64×64 crop occupies exactly 64×64 PNG pixels. Only overviews are resized to
176×117. Arrays remain raw in ignored NPZ files; PNGs alone clip/round to 8 bits.
Programmatic checks verify readable PNGs, nonblank content, text inside the canvas,
and exact crop-axis pixel geometry. No hand editing or palette reduction is used.

| Figure | Bytes | Pixels | SHA-256 |
|---|---:|---|---|
| `seams.png` | 251,539 | 630 × 358 | `23ed4a5dfe40ed5017addc2a99f15a8247674818c95c3c23d404ffd3c7ae43d0` |
| `cues.png` | 303,368 | 840 × 358 | `14ef480e0f3bcb7be4635e8e22168be857b62b166249938449fb706cc5a488a7` |
| `depth.png` | 385,145 | 1050 × 358 | `38827c5c5dc5c76eb4840b2bf59a99f2fedbf591739c571a2f49473321dda4ec` |

All are below 400,000 bytes and the combined 940,052 bytes is below 2,000,000.
Raw reconstruction can overshoot [0,1]: the source-based author profile spans
−0.376706958 to 1.353424668 (2.9462% of channel values outside range); OpenCV spans
−0.349966407 to 1.421593428 (5.3130%). These are clipping diagnostics, not quality
scores. The package defaults to clipped display-ready output; every numerical
comparison explicitly uses clip=False on both sides.

### Depth finding on the fixed crops

[The complete script-generated table](DEPTH.md) measures every supported total depth
1–10 on all four fixed crops, with the unchanged cue parameters and input decoder.
Here brightness/luminance is explicitly the arithmetic mean of RGB (the same proxy
as crop selection), after channel-wise display clipping; near-white is >=0.98, and
SD is population SD. It is a diagnostic, not a quality score. Raw counterparts and
full source/input/hardware/runtime provenance are in results/m2/depth_diagnostics.json.

On this one sample the highlight mean rises from 0.5422 at one level to 0.8018
at the default eight; near-white share rises from 0.05% to 32.91%. Its SD peaks
at six levels (0.2345) then falls to 0.1755 at eight. Whole-image mean is
0.4727–0.4806 over levels 1–8, so global brightness alone hides this local change.
The deeper supported extremes continue the change: ten levels has highlight mean
0.9026 and near-white share 48.46%, with whole mean 0.5164. Those extreme levels
are a labelled extension, not the author default. The shadow mean falls from
0.3885 to 0.2833 between levels 1 and 8; the other crops differ as the table shows.

The review’s approximate values depend on the brightness and clipping definition;
these exact values use the definition above throughout. This observation is
consistent with the paper §4.1/Fig.6 discussion of low-frequency brightness changes;
it is no evidence of a reproduction error or a general verdict about depth.
It motivates the planned M10 depth ablation over multiple scenes. Defaults are
unchanged, and no depth is selected as best after seeing these numbers.

Regenerate the table and all measurements with one command:

```sh
uv run python Evaluation/m2/depth_diagnostics.py
```

## Timing

Seconds, mean ± sample standard deviation; four exposures at each size.

| Width × height | MP/image | Init | Cached update | Init + update | Uncached total |
|---|---:|---:|---:|---:|---:|
| 864 × 576 | 0.498 | 0.3642 ± 0.0150 | 0.5221 ± 0.0552 | 0.8863 ± 0.0626 | 0.8814 ± 0.0209 |
| 1227 × 818 | 1.004 | 1.0925 ± 0.4899 | 1.3260 ± 0.5080 | 2.4186 ± 0.9961 | 2.1173 ± 0.3313 |
| 1728 × 1152 | 1.991 | 1.9716 ± 0.5811 | 3.1260 ± 0.9505 | 5.0976 ± 1.4378 | 5.3525 ± 1.5948 |

Protocol: five timed repeats following one complete warm-up at each resolution;
wall time via perf_counter; sample standard deviation (ddof=1). Four actual sample
exposures are bilinearly resized **before** timing to paper Table-1 geometries. These
are upsampled inputs, not new captured detail; the tiny aspect-ratio change is limited
to this timing exercise. Depth is recomputed per size (9,9,10 total levels).

Init builds four float64 Laplacian image pyramids. Cached update computes cues,
weights, Gaussian weight pyramids, blending and collapse. Init+update is measured per
repeat rather than formed by adding standard deviations. Uncached total invokes the
public fuse function including validation and conversions. Disk I/O, resize, saving
and figure rendering are excluded. Cached and uncached results are checked within
1e−6 during each iteration. No scene or timing repeat is discarded after warm-up.

CPU: 13th Gen Intel(R) Core(TM) i9-13980HX; 32 logical CPUs;
CPU-only, OpenCV one thread. Other process load and CPU power state are uncontrolled.
The large higher-resolution variance is retained. Different hardware, exposure count
(four here vs the paper's three/seven) and code prevent a direct speedup comparison.

## Native runtime execution

Both original author entry points were executed again in this session, through one
command. MATLAB 26.2.0.3433840 (R2026b) Update 1 / Image Processing Toolbox 26.2 and
Octave 11.3.0 / image 2.20.0 both pass the export reconstruction check (max 0)
and the fused agreement target. MATLAB release 2026b and toolbox/function metadata
are recorded by the native driver, with fresh UTC time and driver/MAT hashes added
by the runner. The stale availability record has been replaced. Outputs remain
isolated in reference_matlab/ and reference_octave/.

## Provenance and regeneration

Subset: one static author sample; four 500×752 float32 RGB exposures A→B→C→D;
no registration, perturbation, motion partition or benchmark images. PSNR is numerical
implementation agreement with explicit reference arrays, not no-reference MEF quality.

| Item | Value |
|---|---|
| Reference pin | 03e24695607550dce146ed58e2354a12c843eb99 |
| Comparison execution HEAD | 4700ea6df17f64c54aa948323d86e37d39369583 |
| Working tree dirty at execution | false; exact source hashes below |
| Comparison UTC | 2026-11-06T15:51:43.477508+00:00 |
| CPU | 13th Gen Intel(R) Core(TM) i9-13980HX; 32 logical CPUs |
| Threads | OpenCV 1; CPU only |
| Python / OS | 3.12.3 / Windows-11-10.0.26300-SP0 |
| Seed | None: sample processing is deterministic; synthetic tests have fixed source seeds |
| Timing execution HEAD / UTC | fc9bc623488654dc8b482d6e170989851a4bb57b / 2026-11-06T14:32:02.011025+00:00 |
| Timing generator SHA-256 | 83ee8c9b61e898eafd1548b59274d9dc0fa8f3ae7244ddd51954a0cadd5af37c |

The prior timing run was on a dirty tree because its generator was new. Its exact
generator and code snapshots are committed at b6892270d56705f63c8f403693795dd3ebd7a13c.
Core fusion/pyramid/wrapper files have not changed in this update. Timings and figures
are retained rather than rerun to seek more flattering performance.

| Runtime | Release | Image package/toolbox | Grayscale RGB coefficients | Export check max | MAT SHA-256 |
|---|---|---|---|---:|---|
| Octave 11.3.0 | 11.3.0 | 2.20.0 | 0.298936, 0.587043, 0.114021 | 0 | `a407bae6fccdab3f8e9c8b82fb2de16436ae012290edc1834c10c6a44dee3784` |
| MATLAB 26.2.0.3433840 (R2026b) Update 1 | 2026b | 26.2 | 0.298936021293776, 0.587043074451121, 0.114020904255103 | 0 | `34e2f3806238172425e7d95622e70e090b60a5fbb93f7036efcb95d4534498c0` |

| Package/tool | Version |
|---|---|
| numpy | 2.4.6 |
| opencv-python-headless | 4.14.0.94 |
| scipy | 1.17.1 |
| scikit-image | 0.26.0 |
| matplotlib | 3.11.2 |
| pandas | 3.1.1 |
| Pillow | 13.0.0 |
| pytest | 9.2.0 |
| ruff | 0.17.3 |

| Executed source | SHA-256 |
|---|---|
| `Code/mef/fusion/__init__.py` | `8d57e067560bdfcae6ff0f6f3260b591ab9197c7b66bc951358d09f17dc82536` |
| `Code/mef/fusion/mertens.py` | `a6950d280075688f36f6f131ce4fb64590cc62b5be0f2792654fa7bcd7f30572` |
| `Code/mef/fusion/pyramid.py` | `f7d0a3651b7eac8e083fa0c1153f08e87b4b6e91d2ca6c3dc73928287cfa33cd` |
| `Code/mef/fusion/reference.py` | `ab903c4cf33d7c867cacc04b37b3c91cb14a2aa5f0994b635c6cf3569c933143` |
| `Evaluation/m2/compare_reference.py` | `8df70e9c645f0bc6ab94014addbdaa7db9fb407344d1cc4f347a28da2ee41b65` |
| `Evaluation/m2/make_figures.py` | `93b06c7b175f432c9b1760efcb3a0860a340c49399b09f9e80a505622b40df4c` |
| `matlab/m2_reference.m` | `4db2442a9597d0ecf128e05a92a1f6eaa618522b1f01a2bce51b0c69be1818b4` |

| Input in increasing brightness order | SHA-256 |
|---|---|
| `A.jpg` | `b628eb82ac8f6ac22665b86d8a5082f338d1d9e4952195f3d225acc239fb712d` |
| `B.jpg` | `35c80f312df2c31f967be79e039bd882607978c5ae56d77ab08dd00381dd500c` |
| `C.jpg` | `3e1aa54899d873d6a67e04f390ddce3393b3c3f2bf1c4fda123555d69c4fcac4` |
| `D.jpg` | `61461146cce0e3693be2e937a207646999cc50049d8fd050e75ba20af99ec647` |

No dependency pins changed. Main parameters: exponents (1,1,1), sigma=0.2, epsilon=1e−12,
8 total levels for the native sample, binomial kernel, replicate contrast borders,
symmetric reduction, author expansion, and grayscale coefficients captured from the
runtime. Controlled exact-double experiments and JPEG decoder swaps are labelled
interventions; they do not alter public defaults.

From the repository root:

```sh
uv run python Evaluation/m2/compare_reference.py --run-octave --run-matlab
uv run python Evaluation/m2/compare_reference.py
uv run python Evaluation/m2/make_figures.py
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

Each runtime writes reference.mat plus exact binary arrays and display PNGs beneath
results/m2/reference_octave/ or results/m2/reference_matlab/. Legacy reference/ is ignored.
The fixed checksum/crop manifest, comparison JSON/CSV/NPZ and demonstration/timing
JSON/NPZ remain in ignored results/m2/. JSON records the full interventions, spatial
counts, byte histograms, cross terms, runtime versions, MAT/driver hashes and raw ranges.

## Status and remaining work

- Author execution, intermediate comparisons and native-input fused targets pass in
  MATLAB and Octave. Round 1 is complete in both installed runtimes.
- MATLAB and Python decoded RGB8 bytes are identical; the roughly 41 dB end-to-end
  gap is specific to Octave JPEG decoding. The per-runtime MSE decompositions hold
  grayscale coefficients fixed and separate this effect from precision sensitivity.
- Both runtime releases and image toolbox/package versions are recorded. Installation
  and function-availability questions are resolved. No surrogate reference was used.
- All 100 round-2 benchmark pairs still require the M1 manifest/data/loader handoff and
  a future batch validation task. No benchmark data were fetched or loaded.
- The initial state correction removed the stale runtime blocker and retained the
  verified upstream team-role/access facts. Frozen documents, archive, dependency
  pins and teammate-owned stages remain unchanged.
