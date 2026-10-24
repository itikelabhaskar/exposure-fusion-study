# Misalignment harness and single-sample pilot

Date: 2026-11-06. Scope: PLAN M8 pilot only. Schedule provisional pending team agreement.

Transforms map original pixel centres to perturbed coordinates, stored as float64
2x3 forward matrices. Translations use one uniform random direction per exposure
and seed, shared across magnitudes; rotation is about ((W-1)/2,(H-1)/2), with a
seeded sign per exposure. Separate translation and rotation sweeps, no combination:
translations [0,0.25,0.5,1,2,4] pixels; rotations [0,0.1,0.25,0.5,1] degrees.
The upper-middle exposure (index K//2, C for four inputs) is the unchanged reference:
fixed before outputs, avoids choosing a reference to improve registration results.
Every other exposure is perturbed. Default seed list: 1701–1705; configurable.

Bilinear cv2.warpAffine with BORDER_REFLECT_101; original-to-destination convention.
Exact identity matrices return copies without resampling. Corrections map moving
to reference coordinates. Endpoint error is mean Euclidean displacement between
estimated and exact correction on a fixed 5x5 grid within a 24-pixel border margin.
The interpolation control applies the same transform as the first non-reference
exposure to every image, fuses, then inverse-warps the fusion to the original
coordinate frame: zero relative misalignment, with resampling explicitly retained.
All arms are scored in the common original frame, after the same fixed margin.
For this sample 24 pixels exceeds max translation plus the 1-degree corner motion
and the bilinear support of the perturbation/correction. Larger user schedules
require an explicit adequate margin; the runner rejects an insufficient margin.

Registration: ECC Euclidean and affine plus SIFT/RANSAC partial affine; evaluate
both gradient magnitude and histogram-equalised luminance across exposures.
Grayscale: fixed (0.298936,0.587043,0.114021) on display RGB; no linearisation.
Gradients: Sobel 3x3 magnitude, scale by maximum, float32. Equalisation: 8-bit
rounded luminance then equalizeHist, /255. SIFT sees the corresponding 8-bit image.
ECC uses identity initialisation, at most 80 iterations, epsilon 1e-5, Gaussian 5;
OpenCV returns correlation, not executed iteration count: count is null, cap recorded.
SIFT requires >=6 matches and >=4 RANSAC inliers, ratio 0.75, threshold 2px,
maxIters 2000, confidence 0.99; RNG seeded explicitly. OpenCV one thread.
Failures return an identity correction with converged=false and a reason; never
silently discarded. All-attempt and successful-only endpoint summaries stay separate.
A failed correction is used as identity for fusion and remains flagged in the table.

Before fusion outputs exist, select one preprocessing for each registration method:
lowest mean all-attempt endpoint error over the fixed schedule/exposures/seeds;
failures count their identity-fallback error. Ties: fewer failures then gradient.
This is pilot calibration, not a held-out generalisation test; keep all alternatives.
Default ECC model is Euclidean because injected transforms are rigid. Affine results
are retained separately and the full study may reconsider the model prospectively.

Pilot arms: unregistered, ECC-Euclidean corrected, SIFT corrected, common-transform
control. Aligned fusion is a numerical reference only. PSNR/SSIM are labelled
"deviation from the aligned fusion" throughout; neither measures fusion quality.
SSIM: RGB channel-axis average, data_range=1, Gaussian sigma=1.5, 11px window,
population covariance. Laplacian variance: population variance of 4-neighbour
Laplacian on the same mean-coefficient grayscale, reflect101, cropped first;
this is a sharpness diagnostic only. Fixed 64px input-selected crops are reused
from the frozen input manifest, preserving 100% source pixel scale. No cherry-picking.

Limits: author sample presumed aligned; zero-magnitude estimates expose intrinsic
cross-exposure discrepancies. No quality metric, second fusion method or benchmark
images. Full M8 needs >=15 scenes, both fusion methods, official metrics and team D2.

## Pilot calibration decision (before any fusion pilot output)

Equalised luminance selected for all three registration methods by the rule above.
Across 165 attempts per combination, mean all-attempt EPE is 0.4175px (Euclidean
ECC), 0.4438px (affine ECC), 0.4519px (SIFT), each with zero failures. Gradient
alternatives give 6.6981px/49 failures, 3.7096px/53, and 0.9912px/55 respectively.
All gradient failures are on the darkest exposure; no such attempts were removed.
This fixes pilot preprocessing only; D2 remains provisional. Full magnitude/seed
tables and successful-only summaries are in REGISTRATION.md and ignored JSON.
The status field max_iterations is the requested ECC cap; SIFT uses the separate
RANSAC maxIters=2000 specified above, and reports inliers instead of iteration counts.
