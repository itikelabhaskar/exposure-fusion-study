# Related work: improving Mertens and SPD-MEF, registration, deep comparison points

Scope: our study compares Mertens exposure fusion with SPD-MEF on MEFB (static pairs),
a 30-scene SICE subset, and DeghostingIQA (dynamic), plus a controlled-misalignment study.
Image processing comes first. Deep methods appear only in the labelled list in section d
(and where marked **[deep]**).

**Ver.** column (how each citation was checked, 2026-11-30):
- `pdf`: read in `Project Report/papers/`.
- `web`: authors, title, venue and year confirmed by web search (DBLP, publisher, CVF, author pages).
- `web*`: same, but the one-line method summary comes only from the abstract or a secondary
  description, not the full text.
- `MEFB`: cited only as MEFB's reference list gives it, not checked independently.
- `unverified`: could not be confirmed.

## a. Improving or extending Mertens-style weighted pyramid fusion

Baseline: Mertens, Kautz, Van Reeth, "Exposure fusion", Pacific Graphics 2007, pp. 382–390;
extended as "Exposure fusion: a simple and practical alternative to high dynamic range
photography", Computer Graphics Forum 28(1):161–171, 2009 (`pdf`, `web`). The method takes
per-pixel weights (contrast, saturation, well-exposedness), smooths them with a Gaussian
pyramid, and blends the inputs' Laplacian pyramids. Known weaknesses:
- halos and low-frequency brightness reversal from the coarse pyramid levels;
- loss of fine detail in the brightest and darkest regions, because Gaussian smoothing of
  the weights is heavy;
- dependence on scale: MEF-Net (Ma et al. 2020, §IV) shows Mertens' MEF-SSIM changes with
  resolution except at factors of two;
- a fixed colour treatment.

| Citation | Mertens problem addressed | Method (1–2 lines) | Ver. |
|---|---|---|---|
| Raman & Chaudhuri, "Bilateral filter based compositing for variable exposure photography", Eurographics 2009 Short Papers, pp. 1–4 | contrast weight degrades edges | The bilateral-filter detail layer gives the per-pixel contrast weight. Single-scale. | web* |
| Z. Li, Zheng, Rahardja, "Detail-enhanced exposure fusion", IEEE TIP 21(11):4672–4676, 2012 | fine-detail loss | Solves a quadratic optimisation over a gradient (vector) field to extract fine details, then adds them to a Mertens-type fused image. MEF-SSIM paper: similar mean MOS to Mertens, larger variance. | web*, pdf (via MEF-SSIM paper) |
| S. Li, Kang, Hu, "Image fusion with guided filtering" (GFF), IEEE TIP 22(7):2864–2875, 2013 | noisy, spatially inconsistent per-pixel weights; halo; cost | Splits the image into a base layer and a detail layer. Saliency weights for each layer are refined by a guided filter with different radii. Two-scale, not a full pyramid. (MEFB "GFF".) | web*, pdf (ref.) |
| Shen, Zhao, Yan, X. Li, "Exposure fusion using boosting Laplacian pyramid", IEEE T-Cybern 44(9):1579–1590, 2014 | dull colour and texture | Hybrid local+global exposure weight plus saliency. Boosts the base and detail layers of the Laplacian pyramid separately. Can over-enhance. | web* |
| Paul, Sevcenco, Agathoklis, "Multi-exposure and multi-focus image fusion in gradient domain" (GD), J. Circuits Syst. Comput. 25(10):1650123, 2016 | detail loss from weighted averaging | Fuses luminance gradients by largest magnitude, then reconstructs with a Haar-wavelet/Poisson solver. Chrominance is a weighted mean. MATLAB code public. (MEFB "GD".) | web* |
| Ancuti, Ancuti, De Vleeschouwer, Bovik, "Single-scale fusion: an effective approach to merging images", IEEE TIP 26(1):65–78, 2017 | cost of multi-scale fusion | Derives a single-level approximation of Laplacian-pyramid fusion. | web* |
| Kou, Z. Li, Wen, Chen, "Multi-scale exposure fusion via gradient domain guided image filtering" (GGIF), ICME 2017, pp. 1105–1110 | halos and detail loss from Gaussian weight smoothing; scale dependence | Replaces Gaussian smoothing of the weight pyramid with gradient-domain guided filtering. MEF-Net (§IV) credits it with scale invariance. Rank 1 in SICE's Table I. | web, pdf (via SICE and MEF-Net) |
| Z. Li, Wei, Wen, Zheng, "Detail-enhanced multi-scale exposure fusion", IEEE TIP 26(3):1243–1252, 2017 | detail loss in the brightest and darkest areas | Multi-scale fusion with a detail layer extracted by a weighted structure tensor. The amount of detail is user-adjustable. | web* |
| Kou, Z. Li, Wen, Chen, "Edge-preserving smoothing pyramid based multi-scale exposure fusion", JVCIR 53:235–244, 2018 | halos; detail loss in the brightest and darkest regions | Builds the weight pyramids with edge-preserving smoothing instead of Gaussian smoothing. Costly on phones (per Wang et al. 2020). | web* (vol./pages from a citing bibliography) |
| Wang, Chen, Wu, Z. Li, "Detail-enhanced multi-scale exposure fusion in YUV color space" (DEM), IEEE TCSVT 30(8):2418–2429, 2020 | colour distortion; cost of edge-preserving pyramids | Multi-scale fusion in YUV plus a light detail-enhancement step. About half the cost of edge-preserving-pyramid fusion. (MEFB "DEM".) | web* |
| Hessel & Morel, "An extended exposure fusion and its application to single image contrast enhancement", WACV 2020, pp. 137–146 | out-of-range artifact and low-frequency halo (brightness reversal) | A refined Mertens ("extended exposure fusion", EEF). The same paper uses it for single-image enhancement (SEF). | web* |
| Yang, Cao, Wu, Z. Li, "Multi-scale fusion of two large-exposure-ratio images" (MTI), IEEE SPL 25(12):1885–1889, 2018 | two inputs far apart in exposure (exactly MEFB's setting) | Multi-scale fusion for 2-input stacks. The mechanism was not verified: a follow-up suggests it synthesises intermediate exposures. (MEFB "MTI".) | web (bibliographic only) |
| Liu & Z. Wang, "Dense SIFT for ghost-free multi-exposure fusion" (DSIFT_EF), JVCIR 31:208–224, 2015 | contrast cue; also ghosting | The dense-SIFT descriptor is the activity (contrast) measure, and is also used to suppress moving objects. (MEFB "DSIFT_EF".) | web* |
| "Perceptual multi-exposure fusion" (PMEF) | weak exposure cues | MEFB cites X. Liu, Y. Liu, C. Zhu, IEEE TMM, with no volume given. Only an arXiv paper by Xiaoning Liu (2210.09604) was found; its v2 note says an earlier version was rejected by TMM. It refines the well-exposedness and gradient cues. | **unverified** |
| Bavirisetti et al., "Multi-scale guided image and video fusion" (MGFF), Circuits Syst. Signal Process. 38(12):5576–5605, 2019 | general-purpose guided-filter fusion | Multi-scale guided-filter decomposition. | MEFB |

## b. Beyond SPD-MEF and ghost-free MEF without deep learning

SPD-MEF (Ma, H. Li, Yong, Z. Wang, Meng, L. Zhang, IEEE TIP 26(5):2519–2532, 2017; `pdf`,
`web`) splits each RGB patch into signal strength, structure and mean intensity. The
robust variant rejects patches whose structure disagrees with a reference exposure, and
uses intensity-mapping functions (IMFs). Its own §IV-D lists the limitations: visible halos
near strong edges (it suggests a multi-scale extension), and dependence on the choice of
reference.

| Citation | Problem addressed | Method (1–2 lines) | Ver. |
|---|---|---|---|
| Pece & Kautz, "Bitmap movement detection: HDR for dynamic scenes", CVMP 2010 (extended in JVRB 10(2013) no. 2) | ghosting in Mertens on moving scenes | Sums median-threshold bitmaps across exposures; a non-unanimous pixel counts as motion. Cleans the map with morphology and fills motion areas from the best exposure. Mertens fuses the rest. ("Pece10" in DeghostingIQA.) | web*, pdf (ref.) |
| Gallo, Gelfand, Chen, Tico, Pulli, "Artifact-free high dynamic range imaging", ICCP 2009 | ghosts with respect to a reference | Models the exposure change and flags patches whose content disagrees with the reference (description per Hu et al. 2013). | web (bibliographic) |
| W. Zhang & Cham, "Gradient-directed multiexposure composition", IEEE TIP 21(4):2318–2323, 2012 | static and dynamic scenes | Gradient-based visibility and consistency measures drive the weights. | web* |
| S. Li & Kang, "Fast multi-exposure image fusion with median filter and recursive filter", IEEE TCE 58(2):626–632, 2012 | ghosting, speed | Weights from contrast, brightness and colour dissimilarity, refined by a recursive filter. Motion detection by histogram equalisation plus median filtering. ("Li12" in Fang et al.; "Shutao12" in our dynamic report.) | web*, pdf (ref.) |
| Sen, Kalantari, Yaesoubi, Darabi, Goldman, Shechtman, "Robust patch-based HDR reconstruction of dynamic scenes", ACM TOG 31(6), Art. 203, 2012 | large motion | Patch-based energy that solves alignment and HDR reconstruction jointly. In DeghostingIQA, Sen12, Pece10 and Hu13 fuse their aligned LDR stacks with Mertens09 (Fang et al. §III-A). | web*, pdf |
| Hu, Gallo, Pulli, X. Sun, "HDR deghosting: how to deal with saturation?", CVPR 2013, pp. 1163–1170 | saturated or under-exposed reference | Iterates generalised PatchMatch and IMF refinement to synthesise a latent aligned stack, then fuses it. | web*, pdf (via SPD-MEF) |
| Lee, Y. Li, Monga, "Ghost-free HDR imaging via rank minimization", IEEE SPL 21(9):1045–1049, 2014; Oh, J.-Y. Lee, Tai, Kweon, "Robust HDR imaging by rank minimization", IEEE TPAMI 37(6):1219–1232, 2015 | ghosts as sparse outliers | Low-rank stack plus sparse outliers. Oh15 also aligns the images jointly. Weak on small, random motion (Fang et al.). | web* |
| Z. Li, Zheng, Zhu, Wu, "Selectively detail-enhanced fusion of differently exposed images with moving objects", IEEE TIP 23(10):4372–4382, 2014 | ghosts plus detail loss | Removes ghosts in the LDR domain, then adds selected gradient-domain details to a multi-scale fusion. Ranked 2nd in Fang et al.'s subjective test. | web* |
| Qin, Shen, Mao, X. Li, Jia, "Robust match fusion using optimization", IEEE T-Cybern 45(8):1549–1560, 2015 | moving scenes without pre-alignment | Iteratively matches and fuses patches; fusion uses a random walker. | web* |
| Hayat & Imran, "Ghost-free multi exposure image fusion technique using dense SIFT descriptor and guided filter" (MEFDSIFT), JVCIR 62:295–308, 2019 | ghosts and noisy weights | Dense-SIFT contrast; colour dissimilarity (histogram equalisation plus median filter) for motion; guided-filter weight refinement; pyramid blend. MATLAB code public. | web* |
| Ma, Duanmu, Yeganeh, Z. Wang, "Multi-exposure image fusion by optimizing a structural similarity index" (MEF-Opt), IEEE TCI 4(1):60–72, 2018 | hand-designed weights | Gradient ascent on MEF-SSIMc in image space, from any initial image (Mertens included). Static only; slow (419 s per pair in MEFB). | web, pdf (fetched) |
| H. Li, Ma, Yong, L. Zhang, "Fast multi-scale structural patch decomposition for multi-exposure image fusion" (FMMEF), IEEE TIP 29:5805–5816, 2020 | SPD-MEF's halos and cost | Shows SPD-MEF without explicit decomposition is about 30× faster. A multi-scale version reduces halos. (MEFB "FMMEF".) | web* |
| H. Li, Chan, Qi, Xie, "Detail-preserving multi-exposure fusion with edge-preserving structural patch decomposition" (MESPD), IEEE TCSVT 31(11):4293–4304, 2021 | detail loss of multi-scale SPD | Adds edge-preserving factors to multi-scale SPD, aiming at more bright/dark detail and fewer halos at low cost. | web* |
| Fang, Zhu, Ma, Z. Wang, S. Li, "Perceptual evaluation for multi-exposure image fusion of dynamic scenes", IEEE TIP 29:1127–1138, 2020, §VI | SPD-MEF's motion thresholds are hand-set | Uses MEF-SSIMd to tune SPD-MEF's T_s and T_m. On "Horse", q ranges from 0.885 to 0.971 (Fig. 11). | pdf, web |
| Ma, Duanmu, Zhu, Fang, Z. Wang, "Deep guided learning for fast multi-exposure image fusion" (MEF-Net), IEEE TIP 29:2808–2819, 2020 **[deep]** | cost of MEF at high resolution | A network predicts weights at low resolution; a guided filter upsamples them. Trained on static sequences only. | web, pdf (fetched) |
| Survey: Tursun, Akyüz, A. Erdem, E. Erdem, "The state of the art in HDR deghosting: a survey and evaluation", CGF 34(2):683–707, 2015 | taxonomy of deghosting | — | web |

## c. Camera motion: alignment before fusion

All of these warp the non-reference exposures onto a reference *before* fusion, so either
Mertens or SPD-MEF can run unchanged afterwards. The exceptions are the joint methods
(Sen12, Oh15) and the deep ones, which merge alignment and fusion.

| Citation | Motion model | How | In front of Mertens/SPD | Ver. |
|---|---|---|---|---|
| Ward, "Fast, robust image registration for compositing high dynamic range photographs from hand-held exposures", J. Graphics Tools 8(2):17–30, 2003 | global translation only | Median/percentile-threshold bitmaps (MTB) are exposure-invariant, compared with XOR in a pyramid search. | Drop-in pre-warp. Rotation (our 0.1–1°) is not modelled. | web* |
| Tomaszewska & Mantiuk, "Image registration for multi-exposure high dynamic range image acquisition", WSCG 2007, pp. 49–56 | global homography | SIFT keypoints, RANSAC, planar homography. More accurate on RAW than on LDR inputs. | Drop-in. Same family as our SIFT arm (we fit partial-affine). | web* |
| Evangelidis & Psarakis, "Parametric image alignment using enhanced correlation coefficient maximization" (ECC), IEEE TPAMI 30(10):1858–1865, 2008 | translation / Euclidean / affine / homography | Iterative maximisation of a correlation coefficient invariant to gain and bias. | Our ECC arm (affine, on equalised luminance). | web* |
| Lowe, "Distinctive image features from scale-invariant keypoints", IJCV 60(2):91–110, 2004 | (features) | SIFT descriptors used by our SIFT arm. | — | web |
| Kang, Uyttendaele, Winder, Szeliski, "High dynamic range video", ACM TOG 22(3):319–325, 2003 | dense motion between alternating exposures | Motion-compensated HDR video. The motion model (global plus flow) is **unverified** from the full text. | Too heavy for stills. | web (bibliographic) |
| Zimmer, Bruhn, Weickert, "Freehand HDR imaging of moving scenes with simultaneous resolution enhancement", CGF 30(2):405–414, 2011 | dense optical flow (camera plus object motion) | Variational flow across exposures. Uses the subpixel displacements for super-resolution. | Handles parallax that a homography cannot. | web* |
| Hu, Gallo, Pulli, "Exposure stacks of live scenes with hand-held cameras", ECCV 2012, LNCS 7572:499–512 | non-rigid, camera plus scene | Warps and edits each exposure to match a reference. Their results are shown fused with Mertens. About 3–4 min at 1024×768. | Yes, Mertens after alignment. | web* |
| Gallo, Troccoli, Hu, Pulli, Kautz, "Locally non-rigid registration for mobile HDR photography", CVPR Workshops 2015 | locally non-rigid | Fast: under 700 ms for two 5 MP images on a tablet. | Yes. | web* |
| Oh et al. 2015 (see b) | parametric alignment plus outliers | Low-rank joint alignment and ghost detection. | Replaces fusion (radiance domain). | web* |
| Hasinoff, Sharlet, Geiss, Adams, Barron, Kainz, Chen, Levoy, "Burst photography for high dynamic range and low-light imaging on mobile cameras" (HDR+), ACM TOG 35(6), 2016 | tile-wise translation (handheld) | Captures *constant-exposure* raw bursts, so there is no brightness mismatch to register across. Tile-based FFT alignment, robust Wiener merge, then tone mapping. | Shows the alternative: avoid bracketing. | web* |
| Kalantari & Ramamoorthi, "Deep high dynamic range imaging of dynamic scenes", ACM TOG 36(4), Art. 144, 2017 **[deep]** | optical flow, then a CNN merge | The CNN repairs flow errors. | — | web* |
| Wu, Xu, Tai, Tang, "Deep high dynamic range imaging with large foreground motions", ECCV 2018, pp. 117–132 **[deep]** | no optical flow | HDR merging treated as image translation. | — | web* |

**Relation to our misalignment study.** Our study injects translations of 0.25–4 px and
rotations of 0.1–1° into one exposure. It then registers with ECC (affine, on equalised
luminance) or SIFT (partial-affine). This is the Tomaszewska–Mantiuk / ECC class, and
covers the "small and uniform" camera motion that Fang et al. (§III-A) exclude by assuming
alignment. Ward's MTB would cover our translation arm only. Flow (Zimmer) or non-rigid
methods (Hu 2012, Gallo 2015) are needed only with parallax or object motion. They are
outside our controlled design.

Our numbers (`Evaluation/misalignment/REPORT.md`, 15 scenes):
- Unregistered 4 px shifts cost Mertens −0.106 MEF-SSIM. They cost robust SPD-MEF
  −0.212: its structure-consistency test rejects misaligned patches as "motion", so camera
  shake removes information instead of only blurring it.
- After ECC or SIFT, the loss is −0.002 to −0.003 versus clean (mean endpoint error about
  0.2 px). That is the same order as the resampling-only control arm.
- So for global camera motion, *align, then fuse* is enough. The deghosting machinery of
  section b is not needed for it, and can even hurt.

## d. Deep MEF/HDR methods: outside comparison points only

| Method | Citation | One line | MEFB MEF-SSIM (toolkit, 100 pairs) |
|---|---|---|---|
| DeepFuse | Prabhakar, Srikar, Babu, ICCV 2017 (web) | Unsupervised CNN trained with an MEF-SSIM loss (no intensity term, per MEF-Net §IV); two exposures only. | 0.8968 |
| MEF-Net | Ma et al., IEEE TIP 29:2808–2819, 2020 (web) | Low-resolution weight network plus guided-filter upsampling; static scenes. | 0.9139 |
| IFCNN | Y. Zhang et al., Information Fusion 54:99–118, 2020 (web) | General-purpose CNN fusion framework (multi-focus, IR-visible, multi-exposure). | 0.9432 |
| U2Fusion | Xu, Ma, Jiang, Guo, Ling, IEEE TPAMI 44(1):502–518, 2022 (online 2020) (web) | Unified unsupervised fusion network across tasks. | 0.9304 |
| MEF-GAN | Xu, Ma, X.-P. Zhang, IEEE TIP 29:7203–7216, 2020 (web) | GAN with self-attention for MEF. | 0.7722 |
| Kalantari17 | ACM TOG 36(4), 2017 (web) | Flow alignment plus CNN merge; outputs HDR radiance. | — |
| Wu18 | ECCV 2018 (web) | Flow-free encoder-decoder for large motion; HDR radiance. | — |
| AHDRNet | Yan, Gong, Shi, van den Hengel, Shen, Reid, Y. Zhang, CVPR 2019, pp. 1751–1760 (web) | Attention suppresses misaligned or saturated regions before the merge. | — |
| HDR-Transformer | Z. Liu, Y. Wang, Zeng, S. Liu, "Ghost-free HDR imaging with context-aware transformer", ECCV 2022, pp. 344–360 (web) | Context-aware ViT blocks for ghost-free HDR. | — |

HDR deghosting networks (the last four) output radiance and need tone mapping. They are
trained and tested on Kalantari-style labelled data, so their numbers are not comparable
with MEF-SSIM or MEF-SSIMd on our datasets.

## e. What this means for our project (realistic in MATLAB)

1. **Guided-filter weight smoothing for Mertens (GGIF or GFF style).** Replace the
   Gaussian smoothing of the weight maps at each level with `imguidedfilter`. This targets
   the halo and edge disagreements we see (Balloons, sculpture) and Mertens' scale
   dependence. Cheap, a few lines.
   Expectation: small. MEFB's GFF scores 0.9414, below our Mertens at 0.9757, so a gain
   in MEF-SSIM is not guaranteed.
2. **Hessel & Morel's EEF fix** for the low-frequency halo and out-of-range values. Our
   depth ablation (`Evaluation/ablation/REPORT.md`) shows that the coarse levels carry most of
   the MEF-SSIM: a 6-level pyramid costs −0.031 on MEFB against full depth. Deeper levels
   also raise the near-white share in highlight crops.
3. **A Pece & Kautz MTB motion mask in front of Mertens** for DeghostingIQA. A bitmap sum
   and morphology. In that database, the Mertens-based deghosters Pece10, Sen12 and Hu13
   score 0.89–0.93 MEF-SSIMd against 0.829 for our plain Mertens. This is the cheapest
   classical deghosting control.
4. **Ward MTB as a third registration arm** (translation-only) alongside ECC and SIFT.
   It shows what a rotation-blind aligner leaves behind at 0.1–1°. MATLAB's `imregcorr`
   (phase correlation) is a similar quick option.
5. **Robust SPD-MEF on 2-exposure stacks.** Relaxing or tuning T_s and T_m (Fang §VI)
   could recover its static loss. On MEFB, robust is 0.9400 against baseline 0.9770.
   Tune on held-out scenes only; tuning on the test set would be circular.
6. **The authors' FMMEF MATLAB code** (shipped in MEFB) as a fast, multi-scale SPD
   reference for SPD's halos.

Lower priority:
- Detail-enhancement variants (Li 2012, 2017). MEF-SSIM may not reward them; Ma et al.
  2015 found Li12's MOS no better on average than Mertens.
- MEF-Opt. Too slow (419 s per pair) and it optimises a metric we report.
