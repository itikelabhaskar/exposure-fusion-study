# Published numbers relevant to our setting, next to ours

Every published value below was read from the PDF: `Project Report/papers/`, or a PDF fetched from
the authors' site where marked. Our values come from:
- `Evaluation/static/REPORT.md` (MEFB, 100 pairs, native size);
- `Evaluation/exposure/REPORT.md` (SICE subset, 30 scenes, ≤1024 px);
- `Evaluation/dynamic/REPORT.md` (DeghostingIQA, 20 scenes);
- `Evaluation/m4/*.md` (metric checks);
- `Evaluation/runtime/REPORT.md`.

Two matched-scene and ranking figures were computed for this note, from
`Evaluation/static/scores.csv` and the dynamic report. Their exact inputs are stated where used.

Terms used below:
- MEF-SSIM is the Ma, Zeng, Wang 2015 index. It is computed on luminance (grey) only, in
  the papers and in ours (`matlab/mef_metrics_batch.m`, `rgb2gray`).
- MEF-SSIMc is the colour variant used only by MEF-Opt.
- MEF-SSIMd is the Fang et al. 2020 dynamic-scene index.

## 1. SPD-MEF paper (Ma et al., IEEE TIP 26(5), 2017), Table II

Data: 21 static sequences (Table I), about 340–512 × 512 px, 3–30 exposures.

Metric: MEF-SSIM, authors' code. Fused images come from the original authors or from public
code at default settings. The "SPD-MEF" column is the full *robust* algorithm with fixed
parameters on every sequence (§IV: "we apply the proposed robust SPD-MEF algorithm to all
test sequences (both static and dynamic)").

| Method | Published avg (21 seq.) | Ours, MEFB, the same 21 scene names (2-exposure pairs) | Ours, all 100 MEFB pairs | Ours, SICE five-exposure set |
|---|---|---|---|---|
| Mertens09 | 0.980 | 0.9757 | 0.9757 | 0.9861 |
| SPD-MEF (paper: robust) | 0.982 | baseline 0.9816 / robust 0.9503 | baseline 0.9770 / robust 0.9400 | baseline 0.9849 / robust 0.9802 |
| Li13 (GFF) | 0.970 | — | MEFB GFF 0.9414 | — |
| Shen11 / Bruce14 / Gu12 / Raman09 / Shen15 | 0.951 / 0.914 / 0.894 / 0.876 / 0.772 | — | — | — |

The published row for SPD-MEF beats Mertens on 13 of 21 sequences, with 4 ties. Our
baseline beats Mertens on 14 of the same 21 scene names. Matched-scene means come from
`scores.csv`. All 21 Table I sequences appear in MEFB, as 2-exposure pairs.

Why the numbers differ:
- **Exposure count.** The paper uses 3–30 exposures. MEFB uses two extreme exposures of
  the same scenes. On the same 21 scenes, Mertens drops 0.980 → 0.976. Our SPD baseline
  scores 0.982, the same as the paper's robust SPD-MEF on 3+ exposures, but these are
  different variants. That fits SPD-MEF using structure better when inputs are few, but
  it is not a controlled comparison.
- **The robust variant on two extreme exposures.** Its consistency test compares the
  non-reference exposure against the reference. With only a very dark and a very bright
  input, most patches fail. Acceptance is 0.4% on road and 2.8% on building
  (`Evaluation/static`). So robust drops to 0.950 here, while the paper's robust run on 3+
  exposures scores 0.982. Our SICE five-exposure robust result (0.980) is close to the
  paper.
- **Rounding.** The paper prints 3 decimals.
- **Versions.** Our SPD port matches the authors' current code to ≥105 dB
  (`Evaluation/validation`). The 2017 run's exact code version is unknown.

## 2. MEFB (Zhang, Information Fusion 74:111–131, 2021; arXiv 2007.15156 v1), Table 3

Data: 100 static two-exposure pairs, native size. Metric: MEF-SSIM, MEFB toolkit code.

The PDF in `Project Report/papers` is the arXiv v1. It has 16 algorithms, and Table 3 gives the
MEF-SSIM column. The journal version and toolkit have 21 algorithms. The toolkit's stored
per-pair scores reproduce in our MATLAB to ≤5e-6 for all 2,100 jobs (`Evaluation/m4`).
**Mertens is in neither version.**

| Method | arXiv v1 Table 3 | Toolkit stored (21-method), as reproduced by us | Ours |
|---|---|---|---|
| PMEF | 0.9745 (best in v1) | 0.9736 | |
| FMMEF | 0.9741 | 0.9737 | |
| MTI / PWA | 0.9664 / 0.9664 | 0.9661 / 0.9654 | |
| GD | 0.9647 | 0.9645 | |
| MEFAW / MEFDSIFT | 0.9628 / 0.9612 | 0.9616 / 0.9610 | |
| DEM / MGFF | 0.9593 / 0.9553 | 0.9588 / 0.9549 | |
| DSIFT_EF / GFF | 0.9483 / 0.9431 | 0.9470 / 0.9414 | |
| SPD-MEF | 0.9382 | 0.9377 | robust 0.9400; baseline 0.9770 |
| MEFOpt | 0.9368 | 0.9355 | |
| IFCNN / MEFCNN / MEFNet **[deep]** | 0.9438 / 0.9374 / 0.9148 | 0.9432 / 0.9364 / 0.9139 | |
| U2Fusion / FusionDN / PMGI / DeepFuse / MEF-GAN **[deep]** | not in v1 | 0.9304 / 0.9240 / 0.9360 / 0.8968 / 0.7722 | |
| Mertens | not evaluated | not evaluated | **0.9757** (would rank 1st) |

Caveats:
- **v1 and the toolkit differ by 0.0002–0.0017** for every method. The cause is unknown:
  outputs were possibly regenerated between versions, but we did not check.
- **Which SPD-MEF variant MEFB used.** MEFB's SPD-MEF images are closer to the robust
  variant on 98 of 100 pairs (median 48.5 dB vs 30.0 dB; `Evaluation/validation`). This
  explains MEFB's low SPD-MEF score. Our robust 0.9400 vs their 0.9377 is the
  like-for-like comparison.
- **Mertens's "1st place" is not a controlled comparison.** MEFB's archived outputs are
  JPEG for 53 of 100 pairs, while ours are PNG. Each method's settings are MEFB's. Our
  Mertens uses weights (1, 1, 1) and a full-depth pyramid.
- **MEFOpt scores low here (0.9355).** It optimises MEF-SSIMc and should be an upper
  bound: MEF-Net reports 0.978 for it on another set. The likely causes are MEFB's
  iteration cap or settings, and that it optimises the colour variant. Not checked.
- **Runtime (MEFB Table 4, s/pair).** SPD-MEF 3.48, FMMEF 0.73, GFF 0.88, MEFOpt 419.27.
  The hardware is not stated in the sections read. Ours (i9-13980HX, one thread,
  `Evaluation/runtime`): MEFB robust SPD-MEF 0.26–0.76 s, baseline 0.15–0.40 s, our Mertens
  0.28–0.78 s, OpenCV MergeMertens 0.03–0.11 s.

## 3. SICE (Cai, Gu, Zhang, IEEE TIP 27(4), 2018), Table I

Data: 100 *indoor static* sequences. Indoor scenes were shot with 7–18 exposures (§III-B);
the paper does not state whether every exposure was fused (presumably yes). Native
resolution, mostly 3000×2000 to 6000×4000. Metric: MEF-SSIM.

| Method | Published | Rank /13 | Ours (30-scene subset, five-exposure set, ≤1024 px, MEF-SSIM vs the same five inputs) |
|---|---|---|---|
| Kou17 (GGIF) | 0.937 | 1 | — |
| Ma17 (= SPD-MEF, ref. [2]) | 0.934 | 2 | baseline 0.9849 / robust 0.9802 |
| Mertens09 | 0.931 | 3 | 0.9861 |
| Sen12 / Oh15 / Li13 (GFF) | 0.927 / 0.921 / 0.925 | 4 / 6 / 5 | — |

Why our numbers are higher (about +0.05):
- **Fewer inputs.** We use 5 exposures, not 7–18. MEF-SSIM scores against every input,
  so more inputs make it harder.
- **Resolution.** Our cap is 1024 px, theirs is native. MEF-Net (Fig. 7) shows Mertens'
  MEF-SSIM changes with resolution.
- **Scene set.** Our subset is 30 owner-selected scenes, including outdoor ones. Theirs is
  100 indoor scenes.
- **Variant and code version.** The SPD-MEF variant and code version are unknown.

The ordering is the same in both: SPD-MEF and Mertens are within 0.003 of each other.

PSNR/SSIM against SICE references measure agreement with a human pick from 13 outputs that
include Mertens09 and Ma17. So they are not ground truth (`Evaluation/exposure`).

## 4. Later paper reporting both: MEF-Net (Ma et al., IEEE TIP 29:2808–2819, 2020), Table II

Fetched from the authors' site. Data: 90 static test sequences from 5 sources (including
SICE), 3–9 exposures, 0.2–20 MP, scored at full resolution.

| MEF-SSIM | Mertens09 0.923 · Li13 0.945 · SPD-MEF 0.953 · GGIF 0.958 · DeepFuse 0.862 **[deep]** · MEF-Opt 0.978 · MEF-Net 0.964 **[deep]** |
|---|---|
| MEF-VIF | Mertens09 0.969 · Li13 0.967 · SPD-MEF 0.956 · GGIF 0.972 · DeepFuse 0.926 · MEF-Opt 0.952 · MEF-Net 0.967 |

- This is the only source read where SPD-MEF clearly beats Mertens (+0.030). The authors
  attribute Mertens' deficit to Gaussian weight smoothing at high resolution and to its
  lack of scale invariance. Our ≤1024 px and native-MEFB settings sit where Mertens does
  best (their Fig. 7).
- MEF-VIF, a different metric, reverses the order (Mertens > SPD-MEF), so the ranking
  depends on the metric.

## 5. MEF-Opt (Ma, Duanmu, Yeganeh, Wang, IEEE TCI 4(1), 2018), Table II

Fetched from the authors' site. Data: 24 static sequences. Metric: **MEF-SSIMc (colour)**,
which is not comparable with our grey MEF-SSIM.

| Initial image | Mertens09 0.9449 · Ma15 (patch-wise, SPD precursor) 0.9597 · Li13 0.9533 · Shen11 0.9212 · LE 0.9094 |
|---|---|
| After MEF-SSIMc optimisation | 0.9877–0.9885 for every initial image |

SPD-MEF itself is not in this table. Its Table III: optimisation raised Mertens09's mean
MOS from 7.22 to 7.77 on its set.

## 6. Metric agreement with human scores

| Source, table | Database | Metric | Published | Ours |
|---|---|---|---|---|
| Ma, Zeng, Wang 2015 (TIP 24(11)), Tables II/III | 17 static seq. × 8 algorithms (Mertens07 included) | MEF-SSIM vs MOS | PLCC 0.8928, SRCC 0.8570 (avg over sets); "mean subject" 0.7739 / 0.7459 | not re-run. We validate the code against MEFB's stored values (≤5e-6), not against MOS. |
| same, Fig. 4 | same | MOS ranking | Mertens07 best on average; Li12 second (no numeric value read) | — |
| Fang et al. 2020 (TIP 29), Table II | DeghostingIQA, 20 dynamic seq. × 9 algorithms | MEF-SSIMd, per-scene SRCC with MOS | mean 0.730 printed (column mean 0.7316); MEF-SSIM 0.202 | mean 0.7362 (20 scenes), 0.7474 (19 complete scenes). 18/20 scenes within 0.001. Brunswick 0.833 vs 0.883 (unexplained); Wroclav 0.524 vs 0.383 (one upstream file corrupt, 8 of 9 outputs) |
| same, Table III | database of their ref. [25]: 36 dynamic seq. in 4 sets, 6 deghosting algorithms, tone-mapped | MEF-SSIMd SRCC | 0.755 (MEF-SSIM 0.600) | not run |
| same, Table IV | DeghostingIQA | SRCC vs threshold T = 0.1/0.3/0.5/0.7/0.9 | 0.725/0.731/**0.730**/0.677/0.595 | default T = 0.5 used |

## 7. DeghostingIQA: method ranking (Fang et al. 2020, Table I) vs our MEF-SSIMd

Fang et al. give no per-method MEF-SSIMd values and do not include Mertens. Table I gives
the preference matrix row sums (20 scenes × 8 opponents × 20 votes).

| Method | Table I preference sum | Our MEF-SSIMd mean of the database's own output |
|---|---|---|
| SPD-MEF | 2614 | 0.9527 |
| Li14 | 2120 | 0.9381 |
| Hu13 (fused by Mertens09) | 1971 | 0.9262 |
| Sen12 (fused by Mertens09) | 1909 | 0.8937 |
| Pece10 (Mertens-based) | 1541 | 0.9105 |
| Qin15 | 1431 | 0.8701 |
| Photomatix | 1334 | 0.8681 |
| Lee14 | 959 | 0.8725 |
| Li12 (S. Li & Kang; our "Shutao12") | 521 | 0.8494 |
| **Our Mertens** | — | 0.8286 (median rank 9.0) |
| **Our SPD-MEF baseline / robust** | — | 0.8478 / **0.9632** (median rank 1.5) |

- Spearman correlation between the two columns over the 9 database methods: **0.933**
  (scipy, computed here). This is a method-level aggregate, unlike the per-scene SRCC of
  §6.
- **Our robust SPD-MEF (0.9632) is above the database's own SPD-MEF output (0.9527).**
  Possible reasons, none checked:
  - the code version differs from the 2019 run;
  - the reference-exposure choice differs (the SPD-MEF paper selects the normal exposure);
  - for 5 scenes, we resize inputs to 1024 px with the database's own path.

  Fang et al. Fig. 11 shows one scene moving 0.885–0.971 with T_s and T_m alone. Small
  setting differences can explain a 0.01 gap.
- **Plain Mertens's last place is expected.** It has no motion handling. The same
  Mertens fusion inside Hu13, Sen12 and Pece10 scores 0.89–0.93, so the gap is the
  deghosting front-end, not the pyramid blend.

## 8. Runtime

| Source | Setting | SPD-MEF | Mertens | Ours (closest setting) |
|---|---|---|---|---|
| SPD-MEF paper, Table V | 12 dynamic seq., ≈683×1024×3, MATLAB, 4 GHz CPU | 13.64 ± 0.81 s | — | robust 4.53 s, baseline 1.72 s, Mertens 2.72 s (SICE 1024 px, K = 5, one thread) |
| MEFB Table 4 | 100 pairs, native size | 3.48 s/pair | — | robust 0.26–0.76 s, baseline 0.15–0.40 s |
| MEF-Net §IV | 512s–2048s | MEF-Net ≈1000× faster than SPD-MEF on GPU **[deep]** | — | — |

Runtimes depend on the machine and on the threading (ours is a single thread on an
i9-13980HX), so compare only orders of magnitude.

## 9. Misalignment: no comparable published number

None of the papers read reports fused-image quality (MEF-SSIM) as a function of a
controlled shift or rotation:
- Fang et al. assume aligned sequences.
- MEF-Net keeps only sequences that existing registration aligned.
- Tomaszewska & Mantiuk report registration quality (better on RAW than LDR), but no
  numbers were extracted here.

Our curves (`Evaluation/misalignment`) therefore have no published counterpart. Registration
error (ECC mean about 0.20 px, SIFT 0.16–0.29 px) is the only quantity that could be
compared with registration papers. That comparison is not done.

## 10. Summary of likely reasons for gaps

1. **Exposure count and spread** move MEF-SSIM more than the method does
   (values are Mertens / SPD-MEF):
   - SPD paper (3–30 inputs) 0.980/0.982;
   - MEFB (2 extreme inputs) 0.976/0.977;
   - SICE full stacks 0.931/0.934;
   - our SICE 5-sets 0.986/0.985.
2. **Resolution.** Mertens is not scale-invariant (MEF-Net Fig. 7). At full resolution it
   falls behind SPD-MEF (0.923 vs 0.953). At ≤1024 px and on MEFB it ties.
3. **SPD-MEF variant.** Published "SPD-MEF" is the robust algorithm. On two-exposure
   static pairs, robust loses about 0.03–0.04 to baseline (ours) because of patch
   rejection. MEFB's 0.9377 matches our robust 0.9400.
4. **Output encoding.** 53% of MEFB's archived outputs are JPEG; ours are PNG.
5. **Metric variant.** MEF-SSIM (grey) vs MEF-SSIMc (colour) vs MEF-VIF vs MEF-SSIMd are
   not interchangeable. Rankings flip between MEF-SSIM and MEF-VIF in MEF-Net's Table II.
6. **Rounding and versions.** Published values have 3 decimals. MEFB arXiv v1 and the
   toolkit differ by up to 0.0017.
