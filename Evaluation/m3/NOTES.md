# Source and paper convention audit

Date: 2026-11-06. P = local 2017 paper, §III (equations 1–13) and §III-C.
A = external/spd-mef/SPD-MEF, archive SHA-256
ccb57f824e649bc2f3bb985a5a28aab24c3efc5efb92435c267b4d5dda670359.
Line references below are to that exact unmodified extraction. D = pinned
MEF-SSIMd checkout 7ee7ef699f89b3500fac6fd1d0553e01436d0a86.

| Convention | Executable source | Paper relationship and reproduction ruling |
|---|---|---|
| Defaults | spd_mef.m:64–72: C=0.03²/2, p=4, gSig=.2, lSig=.5, N=21, D=2, exposure threshold .01, Tm=.1, Ts=.8 | Numeric constants agree with §III-C. D stays 2 when N changes unless explicitly passed, unlike the paper’s floor(N/10) schedule. |
| Colour/scale | spd_mef.m:103–106; loadImg.m:45–69: double H×W×3×K, im2double, joint RGB | Matches joint RGB vectors. Public port boundary remains float32 K×H×W×3; work arrays double. |
| Input ordering | reorderByLum.m:3–6; demo.m:9–11 | Sort total RGB brightness ascending before calling. No hidden sort in fusion. |
| Patch extraction | spd_mef.m:105–106,138–153,226–229 | Valid N×N patches only. Sample stride-grid starts, then every remaining terminal index, so all borders have coverage; no patch padding. Exact terminal coverage not specified in paper. |
| Global/local mean | spd_mef.m:129–143 | Global mean includes all RGB values per real/latent image. Local mean averages spatial box means across RGB. Matches equations 6–7. |
| Strength and zero patches | spd_mef.m:146–155 | sigma=sqrt(max(E[x²]-mu²,0)); ed=sigma*sqrt(3N²)+.001. The additive .001 is absent from paper. Zero-strength denominator is finite; desired strength includes the same offset. Identical-image equality therefore has a small regularisation residual. |
| Structural consistency | spd_mef.m:158–175 | Uses covariance/(sigma_i*sigma_j+C), clamps negatives, reference=1, strict >Ts. Paper equation 11 uses >=Ts; equality differs. Code uses population covariance/std, so the equivalent unnormalised-vector constant in equation 10 is 3N²*C, not C itself. |
| Exposure override | spd_mef.m:173–175 | If reference local mean <.01 or >.99, structural gate is forced to 1 before opening. The exact exposure rule is an extra executable convention. |
| Morphology | spd_mef.m:176–179 | Opens each binary structural map with strel('disk',N), MATLAB’s default decomposition. Not described in paper; export exact footprint and preserve erosion/dilation boundary conventions. No output post-processing filter. |
| IMF consistency | imfConsistency.m:7–13 | Histogram-match each ORIGINAL local-mean map to the REFERENCE mean map, 256 bins; accept abs(mapped-reference)<=Tm. This differs from equation 12’s comparison with the reference-to-exposure latent patch mean, and from its strict <Tm. Code governs parity. |
| Reference choice | selectRef.m:3–25; spd_mef.m:108 | K=3 -> middle. Otherwise least exposed 3×3 joint-RGB valid patches at threshold .01, first tie. selectRef sorts internally but returns the sorted index: caller must supply ascending inputs. Paper states the broad rule; exact 3px window/ties are implementation choices. |
| Latent images | spd_mef.m:110–125 | K-1 imhistmatch(reference,other,256) images, RGB matched channel-by-channel, clipped [0,1]. Paper says default imhistmatch settings; code explicitly uses 256 bins. Default runtime settings must not be silently assumed equivalent. |
| Acceptance/replacement | spd_mef.m:182–195,212–220,236–244 | Multiply structural and IMF gates. Rejected original k selects corresponding latent k. IMPORTANT: main loop substitutes the block index but still uses ORIGINAL k’s local mean, ed and structure weight. Desired strength/mean use extended-mask statistics. This is what code executes, and is not the paper’s simple “replace then unchanged fusion” description. Do not silently repair it. |
| Mean weights | spd_mef.m:197–201 | exp(-.5*((global-.5)²/gSig²+(local-.5)²/lSig²))*extended gate, normalised across all 2K-1 images. Matches Gaussian form with gated latent alternatives. |
| Structure weights | spd_mef.m:203–209 | (ed^p*extended gate+.001), normalised over all extended images; desired ed is max(ed*gate). Additional .001 floor absent from paper. Only first K weights feed the patch sum even for substituted latent blocks. |
| Reconstruction/overlap | spd_mef.m:236–251 | Sum selected blocks minus ORIGINAL means, divided by ORIGINAL ed and weighted by ORIGINAL structure weights; normalise entire RGB patch to max accepted ed when norm>0; add extended weighted mean. Uniform overlap count averaging and final clipping to [0,1]. |
| Variant | spd_mef.m:1,61–85; demo.m:15 | Only robust variant is exposed upstream. Native robust comparison must call unchanged entry point. A labelled derived baseline can force original masks=1 and latent masks=0 in an ignored instrumented copy; it is not an upstream baseline API. |
| Sample and resize | test sequence/readme.txt:1–3; demo.m:8–11; downSample.m:11–18 | One supplied aligned 3-PNG sequence. Demo caps longer side at 1024, bicubic. Dynamic D sample is images/Horse/*.png; images/Horse_SPDMEF.jpg is a lossy secondary reference, not lossless ground truth. Native round uses original sample resolutions when <=1024; any resizing must be recorded. |

## Permissions discrepancy

A/spd_mef.m:10–18 grants educational/research use, copying and modification with
notices and restricts commercial use. Earlier “declares no licence” shorthand was
inaccurate for this archive: there is a research-only permission notice, not a
standard open-source licence. Existing no-vendoring policy remains unchanged;
third-party code, original archives and any runtime-instrumented copy stay ignored.
No authors’ code is committed. The port is independently written from this audit.

## Native instrumentation policy

Keep original author files unchanged and hash-verified. Our committed driver may
construct an ignored instrumented copy, preserving its notice, to expose existing
intermediates and the labelled derived-baseline gate switch. Verify robust output
against the unchanged author entry point under MATLAB before trusting exports.
Export exact decoded inputs, footprint, native versions, parameters and hashes.
Octave histogram matching is a labelled approximation; it must never shadow
MATLAB’s own imhistmatch. Runtime-specific outputs remain isolated.

## Verified runtime conventions

MATLAB installed source imhistmatch.m:198–199 defaults to 64 bins and uniform method;
the author explicitly passes 256. histeq.m:20–21,95–100,159–179 uses a 256-bin
source histogram, half occupied-bin tolerance (zero at end bins), first admissible
target CDF and target-bin-centre output. The independent Python implementation
expresses that mapping via inverse cumulative counts, not exact-CDF interpolation.
Local native source audits remain ignored under external/mathworks-audit.

Native strel.m:851–959 uses four periodic-line directions by default, floors radial
repetitions and compensates with axis lines. A closed-form octagon reproduces that
footprint; at N=21 it is 41x41, with top-row width 21. Erosion pads with true and
dilation with false. Exported footprints at N=11,21,31 provide independent checks.

All three supplied PNG hashes equal the dynamic checkout’s three Horse PNG hashes.
Both aliases are loaded and equality-checked; there is only ONE unique sample scene.
Native robust instrumentation is verified exactly against the unchanged MATLAB
entry point. Baseline gate override is labelled derived; Octave uses an approximate
CDF shim and a native-exported footprint because its disk decomposition API differs.

## Agreement and controlled residual check

Default MATLAB agreement is 156.814 dB baseline and 142.050 dB robust; robust max
absolute difference 8.3332e-6. All primary structural, IMF and combined gates are
bit-identical; the native small histogram probe is exact, as are all three footprint
checks. Latent-image differences are only input float32 representation (max 2.97e-8).

Native double(single(I)) holds the public input representation fixed. Agreement
becomes 158.472 dB baseline, 142.071 dB robust (max 8.3549e-6). Thus input rounding
is not the main robust residual: it persists in double box-moment patch-norm and
coefficient overlap arithmetic, whose operation order differs from direct patch
normalisation/overlap loops. We did not isolate the error further between those
operations or change epsilons/defaults to improve it. Both variants exceed 60 dB.

Octave’s approximate histogram mapping changes latent images (max .07451), 2,855
IMF gate values and 728 extended consistency values; structural gates still match.
Robust fused agreement is 61.849 dB, baseline 156.814 dB. It is not a bit-exact
MATLAB replacement. The supplied lossy JPEG agrees at 56.044 dB; JPEG compression
and unspecified upstream settings are confounded, so no causal attribution is made.
