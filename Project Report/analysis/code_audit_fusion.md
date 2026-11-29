# Code audit: Mertens exposure fusion and SPD-MEF

Date: 2026-11-30. Repository `main` at `957245b`. Read-only audit: nothing in the repository
was changed except this file, and nothing was committed.

## Scope and method

**Code reviewed:** `Code/mef/fusion/{mertens,pyramid,reference,spd_mef}.py`;
`matlab/{spd_instrumented,m2_reference,m3_reference,authors_batch}.m`; the tests
`tests/test_{mertens,pyramid,spd_mef,m2_reproduction}.py`; and the validation write-ups
`Evaluation/validation/REPORT.md`, `Evaluation/m2/NOTES.md`, `Evaluation/m2/REPORT.md` and `Evaluation/m3/NOTES.md`.

**References used:**
- **P1.** Mertens, Kautz & Van Reeth, CGF 28(1) 2009 (`Project Report/papers/..._2009_...pdf`), §3.1–3.2
  and §4. The 2007 Pacific Graphics paper has the same formulas.
- **A1.** The authors' Mertens code at `external/exposure-fusion`, pinned commit `03e24695`.
  The working tree is clean.
- **P2.** Ma et al., IEEE TIP 26(5) 2017, §III-A (eqs. 2–8), §III-B (eqs. 9–13), §III-C and §IV.
- **A2.** The authors' SPD-MEF code (`spd_mef.m` and `support functions/`), from the scratchpad
  copy. Its `spd_mef.m`, `selectRef.m`, `imfConsistency.m` and `reorderByLum.m` match
  `external/spd-mef/SPD-MEF` by sha256.

**Checks run.** The audit used synthetic RGB image stacks.

1. `uv run pytest -q Code/tests/test_mertens.py Code/tests/test_pyramid.py Code/tests/test_spd_mef.py`
   passed **86 tests**, and `tests/test_m2_reproduction.py` passed **17**.
2. I wrote independent, loop-level Python transliterations of both authors' codes. They
   implement `imfilter` by explicit padding, MATLAB `histeq` in its err-matrix form,
   `strel('disk')` as an explicit Minkowski sum of lines, and the authors' patch loop with
   `reorderByLum` and `selectRef` included. I compared them with the port.
3. **MATLAB R2026b with IPT 26.2** (the toolbox was available by the time of the second check).
   I ran the unchanged authors' `exposure_fusion`, `spd_mef`, `selectRef`, `imhistmatch`,
   `strel` and `imopen` on synthetic inputs and compared the results with the port. Each run took
   less than 10 s.

**Verdict scale:**
- **Correct**: matches the authors' code, and the paper where the paper is specific.
- **Deviation-documented**: differs from the paper or the code, and the difference is written
  down in the repository.
- **Deviation-undocumented**: differs, and nothing in the repository says so.
- **Bug**: wrong with respect to its own stated intent.

**Severity** is the effect on the project's reported results: High, Med or Low.

---

## Part A: Mertens exposure fusion

| # | Component | Paper (P1) | Authors' code (A1) | Ours | Verdict | Sev. |
|---|---|---|---|---|---|---|
| A1 | Grey conversion | §3.1: "greyscale version", no coefficients | `rgb2gray` on double RGB, `exposure_fusion.m:110`; MATLAB 26.2 gives (0.298936021293776, 0.587043074451121, 0.114020904255103) | Explicit tuple; default is Octave's rounded (0.298936, 0.587043, 0.114021), `mertens.py:25,73` | Deviation-documented (see the note below the table) | Low |
| A2 | Laplacian stencil and border | §3.1: "Laplacian filter", absolute value; stencil and border unspecified | `[0 1 0;1 -4 1;0 1 0]`, `imfilter(...,'replicate')`, `abs`, `exposure_fusion.m:106,111` | Same stencil, `scipy correlate` mode `nearest` (= replicate), `abs`, `mertens.py:74–75` | Correct | – |
| A3 | Saturation | §3.1: "standard deviation within R, G, B" | `sqrt(Σ(c−μ)²/3)`, the population SD, `exposure_fusion.m:123–124` | Same formula, `mertens.py:76–77` | Correct | – |
| A4 | Well-exposedness | §3.1: `exp(−(i−0.5)²/2σ²)`, σ=0.2, applied per channel then multiplied | `exp(-.5*(c-.5).^2/sig.^2)`, sig=.2, product of R, G, B, `exposure_fusion.m:129–136` | `prod(exp(-0.5*(x-0.5)²/σ²), axis=-1)`, σ=0.2, `mertens.py:78,89` | Correct | – |
| A5 | Exponents | §3.1 product `C^ωC·S^ωS·E^ωE`; ω=0 disables a measure; §4: ω=1 "in most examples" | A measure is used only if its exponent is >0, `exposure_fusion.m:66–74`; example uses [1 1 1] | Defaults (1,1,1); a measure is skipped when its exponent is 0; negative exponents are rejected, `mertens.py:40–46,135–141` | Correct (rejecting negatives is stricter than the authors' code, which silently skips them) | – |
| A6 | Epsilon and normalisation | §3.2: `Ŵ = W / Σ W`, no zero guard | `W + 1e-12`, then divide by the sum over K, `exposure_fusion.m:77–78` | `+epsilon` (1e−12) per exposure, float64 sum and division, `mertens.py:142–143` | Correct | – |
| A7 | Weight precision | – | Double throughout | Weights are cast to **float32** at `mertens.py:144` before their Gaussian pyramids; inputs are float32 by contract | Deviation-documented (`Evaluation/m2/NOTES.md`, precision experiment) | Low |
| A8 | Pyramid kernel | §3.2 cites Burt and Adelson; kernel not given | `[.0625 .25 .375 .25 .0625]`, separable, `pyramid_filter.m:34` | `KERNEL`, same values, separable `correlate1d`, `pyramid.py:16,44–47` | Correct | – |
| A9 | Downsample | Unspecified | `imfilter(...,'symmetric')` horizontal then vertical, keep 1-based odd samples `R(1:2:r,1:2:c)`, `downsample.m:42–51` | `mode='reflect'` (= MATLAB symmetric), keep `[::2, ::2]` (0-based even samples, the same pixels), size ceil(n/2), `pyramid.py:71–79` | Correct | – |
| A10 | Upsample and odd sizes | Unspecified | Replicate-pad the coarse level by 1 px, zero-insert ×4, zero-padded `imfilter`, crop `3:r−2−odd`, `upsample.m:44–56`; `odd = 2·size(I) − size(J)`, `laplacian_pyramid.m:59` | Same steps: `np.pad(edge)`, insert ×4, `mode='constant'`, crop `[2:2+h]` with h = 2n−odd, `pyramid.py:102–107`; target size must be 2n or 2n−1 | Correct | – |
| A11 | Depth rule | §4 discusses height limits only | `nlev = floor(log(min(r,c))/log(2))` total levels, `gaussian_pyramid.m:41–44`, `laplacian_pyramid.m:47–50` | `bit_length()−1` = floor(log2 n) total levels, at least 1, `pyramid.py:50–57` | Correct. Only n=1 differs: the authors' code gives 0 levels and crashes; ours gives 1. This is documented. | – |
| A12 | Laplacian build, blend, collapse | §3.2: `L{R}ˡ = Σ G{Ŵ}ˡ L{I}ˡ`, then collapse; per colour channel | `exposure_fusion.m:81–98`, `laplacian_pyramid.m:55–64`, `reconstruct_laplacian_pyramid.m:48–54` | `laplacian_pyramid` (`pyramid.py:136–153`), `blend_pyramids` (`mertens.py:147–181`, weight pyramid depth equal to the image pyramid depth), `reconstruct` (`pyramid.py:156–174`); float64 accumulation | Correct | – |
| A13 | Clipping | Mentions out-of-range values; suggests one "can simply fix" them by "shifting and scaling" | No clipping (raw output; MATLAB `imwrite` clips on save) | Clip to [0,1] by default, `mertens.py:179–180`; `clip=False` gives the raw result | Deviation-documented (`Evaluation/m2/NOTES.md`; the NOTES call clipping "unspecified" by the paper, but the paper suggests shift-and-scale) | Low |
| A14 | dtype | – | Double | float32 in and out, float64 inside, `mertens.py:28–37,181` | Correct for the repository contract (AGENTS §6) | – |
| A15 | OpenCV wrapper | – | – | `cv2.createMergeMertens` with explicit (1,1,1), RGB×255 float32, `reference.py:10–30` | Correct. It is a sanity check only and is not used by the method. | – |

**Note on A1.** The default grey tuple is documented in `Evaluation/m2/NOTES.md`. What is not
documented is that the validation ran with MATLAB's coefficients (`Evaluation/validation/validate.py:167`),
while every study calls `mertens.fuse` with the default Octave tuple
(`Code/mef/experiments/methods.py:15`, all `configs/*.toml` have empty parameters). The
configuration that was validated is therefore not the one that produced the study results.

### Mertens evidence

**MATLAB, unchanged `exposure_fusion(I,[1 1 1])`.**
- Input: 63×71×3, 3 exposures, 8-bit, flat blocks plus noise.
- Ours with the runtime grey coefficients, `clip=False`: max |d| **3.52e−8**, **157.7 dB**.
- Ours with the default (Octave) tuple: max |d| **5.99e−6**.
- The authors' raw output spans [−0.1767, 0.9599], so clipping really does change values.

**Python transliteration of A1**, run with exact MATLAB coefficients on 4 shapes (37×53, 64×64,
33×32, 95×71, all with 5–6 levels):
- Fused max |d| **3.7e−8 to 4.5e−8** (157.2–157.4 dB); weight max |d| 2.98e−8, which is the
  float32 cast.
- On 3 piecewise-flat 8-bit stacks: max |d| ≤ 4.84e−8.

**Effect of the default grey tuple (A1)**, compared with exact coefficients:
- Fused max |d| 1.2e−7 to 4.2e−5; weight max |d| up to 1.8e−4.
- **No 8-bit output code changed** in the 3 flat-block trials.

**Depth rule.** `floor(log(n)/log(2))` (in double) equals `bit_length()−1` for every n in
2..69,999. The only mismatch is n=1. The OpenCV profile's `logf` rule also matches
`default_levels(rule="opencv")` for every n < 20,000 (checked with a numpy float32 proxy).

**float32 input boundary.** On exact-double x/255 inputs, ours against the double transliteration
gives max |d| 2.28e−7 (153.0 dB).

**Project validation** (`Evaluation/validation/REPORT.md`; I could not re-run it here): 100/100 pairs
pass, minimum 56.98 dB, median 79.22 dB, **worst max |d| 0.121**.

---

## Part B: SPD-MEF

| # | Component | Paper (P2) | Authors' code (A2) | Ours (`spd_mef.py`) | Verdict | Sev. |
|---|---|---|---|---|---|---|
| B1 | Patch size and stride | §III-C: N=21, D=⌊N/10⌋ | `wSize=21`, `stepSize=2` fixed (it does not scale with N), `spd_mef.m:67–68` | `patch_size=21`, `stride=2` fixed, `:124–125` | Correct; the ⌊N/10⌋ difference is documented in m3 NOTES. No study changes N. | – |
| B2 | Patch extraction and coverage | Moving window, stride D; overlaps averaged | Valid patches only; starts at `1:step:max` plus every remaining terminal start, `:226–229` | The same grid, `:274–281` | Correct | – |
| B3 | Decomposition (mean, strength, structure) | Eq. 2: joint RGB vector of 3N² values; c = ‖x̃‖, s = x̃/c, l = μ | Joint mean via `filter2` per channel, then averaged, `:138–144`; σ² = E[x²] − μ² over the joint vector, `:146–154`; `ed = σ·√(3N²) + 0.001`, `:155` | `mu = box(mean_c X)`, `var = box(mean_c X²) − mu²`, clamped at 0, `strength = σ√(3N²) + 0.001`, `:196–206` | Correct; the +0.001 is code-only and documented | – |
| B4 | Colour handling | Joint RGB (Fig. 2 argument) | Joint; scalar mean added to all 3 channels, `:244` | Joint; scalar `desired_mean` repeated over channels, `:283–285` | Correct | – |
| B5 | Strength exponent p | Eq. 5: S = ‖x̃‖ᵖ, p=4 | `ed.^p .* gate + 0.001`, normalised over 2K−1, `:203–206` | `strength**p * mask + 0.001`, normalised over all images, `:249–253` | Correct (epsilons documented) | – |
| B6 | Desired strength | Eq. 3: max cₖ | `max(ed .* cMapExd)` over 2K−1, `:208–209` | `max(strength*mask)`, `:254` | Correct | – |
| B7 | Mean weights | Eq. 7: Gaussian in global μₖ and local lₖ, σg=0.2, σl=0.5, centres 0.5 | `exp(-.5*((gMu-.5)²/gSig² + (lMu-.5)²/lSig²)) .* gate`, normalised over 2K−1; gMu = mean over the whole image and all channels, `:129–133,198–201` | The same formula, `:197,235–248`. It raises an error if the denominator is 0; that cannot happen with the defaults, because the reference gate is 1 and the minimum is exp(−3.625). | Correct | – |
| B8 | Desired mean | Eq. 6 | `Σ muMap·lMu` over 2K−1, `:244` | `Σ mean_weights·mu`, `:255` | Correct | – |
| B9 | Patch synthesis and normalisation | Eqs. 4 and 8: ŝ = s̄/‖s̄‖, x̂ = ĉŝ + l̂ | Direct loop: `rBlock = Σ sMap(k)(block−lMu(k))/ed(k)`, normalised to maxEd if norm > 0, `:236–244` | Closed form: the patch is Σ αₑXₑ + β; its norm comes from box moments and covariances of all extended pairs; gain = ĉ/norm, or 0 if norm = 0, `:257–272` | Correct (the same algebra, computed differently). MEFB residual 1.63e−4 at worst, ≥105.8 dB. | – |
| B10 | Overlap averaging and clipping | "Averaged" | Sum / `countMap`, then clip to [0,1], `:245–251` | `_scatter` (padded box sum) for the counts and coefficients, divide, clip, float32, `:282–289` | Correct; clipping is code-only | – |
| B11 | Reference selection | §III-B: middle image if K=3, else the one with the fewest under- or over-exposed patches | `selectRef`: **`reorderByLum` first** (`selectRef.m:12`); K=3 gives 2; otherwise the argmin of the count of 3×3 joint means <0.01 or >0.99; the threshold is fixed at 0.01 and ignores `exposureThres`. The returned index is in **sorted** order but indexes the **unsorted** stack, `spd_mef.m:108` | No hidden sort; counts are taken in the given order, so the index is always correct for the given stack. K=3 gives 1. The threshold is the `exposure_threshold` argument. `:105–114,180–184` | Equal to the authors' code whenever the input is ascending by RGB sum. The hidden sort is documented in m3 NOTES ("caller must supply ascending inputs"). The `exposure_threshold` coupling is **undocumented**. | Low |
| B12 | Structural consistency | Eq. 10: ρ = (x̃ᵣᵀx̃ₖ + ε)/(‖x̃ᵣ‖‖x̃ₖ‖ + ε); eq. 11: ρ ≥ Ts → 1 | `(crossSigma + C)./(σᵢσⱼ + C)` (per-element moments), clamp <0 to 0, `> Ts` → 1, `:158–172` | The same, `ratio = (cov + C)/(σᵢσ_ref + C)`, clamp, `> threshold`, `:220–224,75–80` | Correct (matches the code). The paper differs in two ways, both documented in m3 NOTES: ≥ vs >, and a per-element C, which is equivalent to ε = 3N²C ≈ 0.595 in eq. 10's units. | – |
| B13 | Constant C | ε = ½(0.03·L)², with L = 1 | `0.03^2/2`, `:72` | `0.03**2/2`, `:129` | Correct | – |
| B14 | Reference-clipped override | Not in the paper (§III-B relies on ε) | Gate forced to 1 where the reference local mean is <0.01 or >0.99, before the opening, `:173–175` | Inside `structure_acceptance`, also before the opening, `:76–80,222–224` | Correct (a code-only rule, documented) | – |
| B15 | Morphological opening | Not in the paper | `imopen(sRefMap(:,:,k), strel('disk', wSize))`: radius = **patch size** (21), MATLAB's default 4-line decomposition, on a double 0/1 map, `:176–179` | `disk_footprint(patch_size)`, a closed-form octagon (41×41, 1,461 px; a Euclidean r=21 disk has 1,373 px); `cv2.erode` with border 1, then `cv2.dilate` with border 0, `:54–72,212–230` | Correct | – |
| B16 | Brightness (IMF) consistency | Eq. 12: \|lₖ − l′ₖ\| < Tm, where l′ₖ is the patch mean of the **latent image** (reference mapped to exposure k) | `imhistmatch(lMu_k, lMu_ref, 256)`: maps the **local-mean map of exposure k** onto the reference's, then `\|·\| <= Tm`, `imfConsistency.m:11–13` | `histogram_match(mu[i], mu[ref])`, then `<= threshold`, `:231–232,83–84` | Correct (matches the code). The differences from the paper (direction, what is matched, < vs ≤) are documented. | – |
| B17 | Histogram matching | §III-C: `imhistmatch` "with the default settings" (the default is 64 bins) | 256 bins explicitly; `histeq` rule: 256-bin source, half-bin tolerance that is 0 at the end bins, first admissible target CDF, outputs at bin centres; RGB per channel; clip to [0,1], `:119–122` | `histogram_match`, `searchsorted` form of the same rule, `:21–51` | Correct (the 256-vs-64-bin difference from the paper is documented) | – |
| B18 | Extended 2K−1 stack | K−1 latent images: the reference mapped to each other exposure; a rejected patch is replaced by the latent patch | `imgSeqColorExd(:,:,:,s4+count) = imhistmatch(ref, img_i)`, `:111–125`; latent gate = 1 − gate, `:186–195`; `indM` chooses the block, `:212–220` | `extended` and `latent_index` in the same order, `:187–194`; `mask[latent] = 1 − mask[i]`, `:234` | Correct | – |
| B19 | **Replacement quirk** | "the fusion process remains the same" after replacement, i.e. the latent patch's own l, c and S would be used | The loop takes the **substituted block** but subtracts the **original** `lMu(k)`, divides by the **original** `ed(k)` and weights by the **original** `sMap(k)` (gated to about 0.001/Σ), `:238–240`. The mean and strength use the latent statistics (B6–B8). | `a = sw[:k]/strength[:k]`; `alpha[latent] = a[i](1 − mask)`; `beta = −Σ a·mu[:k]` (original means), `:256–265` | Deviation-documented (from the paper): the port follows the code, as stated in m3 NOTES and the module docstring. The report does not describe what this means for results. | Low (see S2) |
| B20 | Baseline variant | §III-A (no consistency check); the paper ran the **robust** variant on all of its static and dynamic tests (§IV) | Not released; `spd_instrumented.m:25–28` forces gate = 1 for the originals and 0 for the latent images, keeping the 2K−1 normaliser | K images only, mask = 1, `:189,210` | Correct: equivalent because a uniform rescaling of the structure weights cancels in the normalisation. Using baseline as the static primary is decision D5 in PROTOCOL.md, and the limitation is stated in the report. | – |
| B21 | dtype and purity | – | Double | float32 in and out, float64 inside, inputs unmodified, `:146–152,289` | Correct | – |
| B22 | Unused helper | – | – | `decompose()` (`:12–18`) is used only by tests | Note | – |

### Parameter defaults (P2 §III-C vs `spd_mef.m:64–72` vs `spd_mef.py:117–139`)

| Parameter | Paper | Authors' code | Port | Verdict |
|---|---|---|---|---|
| p | 4 | 4 | 4.0 | match |
| σg / σl | 0.2 / 0.5 | 0.2 / 0.5 | 0.2 / 0.5 | match |
| μc / lc | 0.5 / 0.5 | 0.5 (literal, `:198`) | 0.5 / 0.5 | match |
| N / D | 21 / ⌊N/10⌋=2 | 21 / 2 fixed | 21 / 2 fixed | match at the defaults |
| Ts / Tm | 0.8 / 0.1 | 0.8 / 0.1 | 0.8 / 0.1 | match (comparison operators follow the code) |
| ε (C) | ½(0.03)² | 0.03²/2 | 0.03²/2 | match (per-element form follows the code) |
| exposure threshold | not given | 0.01 (`selectRef` default 0.01, independent of it) | 0.01 (also drives the reference choice) | default matches; coupling differs (B11) |
| strength / structure eps | none | 0.001 / 0.001 | 0.001 / 0.001 | code |
| histogram bins | default (64) | 256 | 256 | code |
| morphology | none | strel('disk', 21) | `disk_footprint(21)` | code |
| ref window | not given | 3 | 3 | code |

Mertens defaults (σ=0.2, ω=(1,1,1), ε=1e−12, binomial kernel, depth ⌊log₂ min⌋, replicate
contrast border, symmetric reduction, authors' expansion) all match A1. Where P1 states a value,
they match P1 as well.

### SPD-MEF evidence

**MATLAB, unchanged `spd_mef` on synthetic dynamic scenes** (a moving block, clipping and noise;
thousands of rejected gate entries in each). The reference index was identical in every case.

| Scene | Port vs MATLAB max \|d\| | PSNR |
|---|---:|---:|
| K=2, 70×64 | 3.8e−6 | 136.6 dB |
| K=3, 72×81 | 4.1e−7 | 156.2 dB |
| K=4, 67×75 | 3.3e−7 | 156.1 dB |

**MATLAB primitives:**
- `getnhood(strel('disk',r))` equals `disk_footprint(r)` **exactly for every r = 3..40**.
- `imopen(·, strel('disk',21))` against the port's `cv2` erode and dilate, on 6 blobby
  120×150 maps that touch the borders: **0 differing pixels** in every map.
- `imhistmatch(·,·,256)` against `histogram_match`, on a 2-D double case and an RGB case:
  max |d| **0**.

**Python transliteration** (independent err-matrix `histeq`, Minkowski-sum `strel`, author loop):
- `histogram_match` max |d| **0** over 200 random cases.
- Robust K=2..5: every consistency gate is identical, fused 136.7–156.8 dB.
- Baseline K=3 and K=4: max |d| 2.98e−8.

**Size of the replacement quirk.** On three synthetic dynamic scenes (K=3, 4, 5), the authors'
behaviour, which the port reproduces at 144–156 dB, differs from the paper-faithful reading by
**26.6–27.7 dB** (max |d| 0.22–0.33).
- The mechanism is that a substituted block gets structure weight ≈ 0.001/Σ. The rejected
  exposure therefore contributes almost no structure, and the latent patch's structure weight
  sits in the normaliser but is never applied.
- The suspected DC leak from subtracting the original mean is negligible: the joint-mean offset
  of fused patches with substitutions is at most 0.0009.

**Reference selection with unsorted input** (synthetic K=4 stack, gains 0.02/0.6/3/30, given in
the order [0.6, 0.02, 3, 30]):
- MATLAB `selectRef` returns 2, which in the given order is the **darkest** image (gain 0.02).
- The port returns 0, the gain-0.6 image, which is the intended choice.
- Fused port vs MATLAB: **26.2 dB**.
- Pathological counterexample: a pure-blue image (luma 0.103, RGB sum 0.9) and a pure-green one
  (luma 0.117, RGB sum 0.2) sort in opposite orders by Rec.601 luma and by RGB sum.
- With `exposure_threshold` = 0.01 / 0.05 / 0.1 / 0.3, the port's reference is 1 / 1 / 2 / 2.
  The authors' code would always use 0.01.

**Project validation** (`Evaluation/validation/REPORT.md`, not re-run): baseline 100/100 pairs, min
105.87 dB; robust 100/100, min 105.82 dB, worst max |d| 1.63e−4. The m3 sample has bit-identical
gates and footprints (`Evaluation/m3/NOTES.md`).

---

## Part C: MATLAB glue, tests and reports

- **`spd_instrumented.m`: Correct.** Five anchored patches are each asserted unique. The baseline
  switch sits before `% computing weighing map`, so `indM` and `maxEd` follow from it.
  `m3_reference.m:42` asserts that the robust result with no options equals the unchanged entry
  point exactly.
- **`authors_batch.m`: Correct for MEFB.**
  - It reads images with `double(imread)/255`. That matches `im2double` only for 8-bit files; a
    16-bit input would be scaled wrongly. MEFB is 8-bit, so there is no effect.
  - It passes inputs "darkest first" by **manifest luma order**. Because of B11, the authors'
    robust run is correct only if that order is also ascending by RGB sum. The 100/100 robust
    parity shows this held for MEFB.
- **`m2_reference.m`: Correct.** It re-derives the cues outside the authors' private subfunctions
  and asserts that their reconstruction equals the original output to below 1e−12.
- **Test coverage: adequate for invariants; gaps in robust SPD-MEF.**
  - No synthetic test exercises a real rejection or replacement, `select_reference`, the
    replacement quirk, the complete footprint (only shape and two rows are checked), or
    `histogram_match` beyond two 3-pixel cases.
  - The authors'-convention pyramid is checked only by one impulse (`test_pyramid.py:53–58`).
  - These paths are verified only by the dataset validation, which CI cannot run.
- **`Evaluation/validation/REPORT.md`: numbers consistent with the method.**
  - The report text (`Project Report/report/sections/validation_static.tex:39–43`) explains the worst
    Mertens differences as pixels where "all three quality measures are close to zero in every
    exposure", calling it "the same effect round 1 traced in detail".
  - Round 1 found the opposite (`Evaluation/m2/NOTES.md`, precision experiment): "only one of those
    1,419 has max contrast across all four exposures ≤1e−6", and only 10 affected pixels are below
    the epsilon floor. The traced cause was input rounding turning an exact-zero contrast in one
    exposure into 1.7e−8 while the other exposures still had contrast.
  - `Evaluation/project/VISUAL_QA.md:20–21` bases the claim on looking at the heat maps only.

---

## Prioritised findings

### Confirmed (each reproduced by a check above)

None of these changes a reported number. Neither implementation has a defect that affects the
studies.

1. **B11, reference selection.** The port lets `exposure_threshold` also choose the reference
   (`spd_mef.py:181`); the authors' `selectRef` always uses 0.01.
   - Deviation-undocumented, **Low**: no config changes `exposure_threshold`.
   - Evidence: the reference index moves 1 → 2 as the threshold goes 0.01 → 0.1.
2. **A1, grey coefficients.** The validated Mertens configuration (MATLAB coefficients,
   `validate.py:167`) is not the one used in the studies (default Octave tuple, `mertens.py:25`).
   - The default itself is documented; the gap between validated and shipped configurations is
     not. **Low**.
   - Measured effect: max |d| 5.99e−6 against MATLAB, and up to 4.2e−5 on synthetic
     flat-block stacks, with **0 changed 8-bit codes** in 3 trials. It was not measured on MEFB
     (no data here).
3. **B11 / C, authors' code bug that the port does not inherit.** `selectRef.m:12` sorts
   internally but returns the sorted index, and `spd_mef.m:108` applies it to the unsorted stack.
   - Confirmed in MATLAB: given an unsorted stack, it picks the darkest image, and the result is
     26.2 dB from the port.
   - The port is correct. `authors_batch.m` and the parity validation rely on manifest luma order
     coinciding with RGB-sum order. That held for all of MEFB, but it is not guaranteed in general
     (pathological counterexample above).
   - Documented in m3 NOTES; **Low**.
4. **A13, Mertens clipping.** The NOTES say clipping is "unspecified" by the paper, but P1 §4
   suggests shifting and scaling instead. The repository's choice of clipping is fine and the
   authors' raw output does go below 0 (−0.177 here). The documentation line is just imprecise.
   **Low**.

### Suspected (plausible; I could not confirm them without the datasets)

1. **S1, report explanation.** The report's account of the worst Mertens differences
   (`validation_static.tex:39–43`) contradicts round 1's measured mechanism. The worst MEFB
   difference (max |d| 0.121) has not been attributed by measurement.
   - **Low–Med** for report accuracy; the numbers are unaffected.
   - Fix: measure the MEFB worst pixels, or quote the round-1 mechanism.
2. **S2, replacement quirk in the report.** The report describes robust SPD-MEF in paper terms
   ("replaced by a latent patch", `methods.tex:39–43`) and attributes robust static artefacts to
   replacement (`closing.tex:44`, `slides.tex:160`).
   - In the executed code, replaced patches contribute latent **means and strengths** but
     essentially **no structure**.
   - On synthetic scenes this differs from the paper's reading by about 27 dB.
   - Robust results characterise the authors' released code, not necessarily the paper's
     algorithm. This is documented in m3 NOTES but not in the report. **Low–Med** (interpretation).
3. **S3, test gaps** (Part C). The correctness of robust SPD-MEF, the morphology, the
   histogram matching and the authors'-mode pyramids rests on dataset-level validation that does
   not run in CI. A regression in these paths would go unnoticed without data. **Low**.
4. **S4, analytic-norm residual.** The port's closed-form patch norm gives 1.63e−4 worst on MEFB,
   against ≤5e−6 on synthetic scenes. This is consistent with the m3 NOTES operation-order
   explanation (box moments vs direct loops), and still above 105 dB. No defect is suspected; it
   is listed so it is not mistaken for one. **Low**.
