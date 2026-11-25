# Registration endpoint error — single-sample pilot

All attempts count; failures use identity. Error in pixels. Successful-only
means remain separate. No fusion-quality conclusion follows from these errors.

| Method | Preprocessing | Attempts | Failures | Mean all EPE | Mean success EPE |
|---|---|---:|---:|---:|---:|
| ecc_affine | equalized | 165 | 0 | 0.4438 | 0.4438 |
| ecc_affine | gradient | 165 | 53 | 3.7096 | 4.7594 |
| ecc_euclidean | equalized | 165 | 0 | 0.4175 | 0.4175 |
| ecc_euclidean | gradient | 165 | 49 | 6.6981 | 8.8627 |
| sift | equalized | 165 | 0 | 0.4519 | 0.4519 |
| sift | gradient | 165 | 55 | 0.9912 | 0.7320 |

Per magnitude: first average the three non-reference exposures within each
seed, then mean ± sample SD over five seeds (ddof=1). All failures retained.

| Kind | Magnitude | Method | Preprocessing | EPE mean ± SD | Failed / attempted |
|---|---:|---|---|---:|---:|
| rotation | 0.0 | ecc_affine | equalized | 0.4406 ± 0.0000 | 0 / 15 |
| rotation | 0.0 | ecc_affine | gradient | 1.5445 ± 0.0000 | 5 / 15 |
| rotation | 0.0 | ecc_euclidean | equalized | 0.4232 ± 0.0000 | 0 / 15 |
| rotation | 0.0 | ecc_euclidean | gradient | 1.3369 ± 0.0000 | 5 / 15 |
| rotation | 0.0 | sift | equalized | 0.4554 ± 0.0000 | 0 / 15 |
| rotation | 0.0 | sift | gradient | 0.5154 ± 0.0000 | 5 / 15 |
| rotation | 0.1 | ecc_affine | equalized | 0.4462 ± 0.0120 | 0 / 15 |
| rotation | 0.1 | ecc_affine | gradient | 1.8032 ± 0.0093 | 5 / 15 |
| rotation | 0.1 | ecc_euclidean | equalized | 0.4216 ± 0.0123 | 0 / 15 |
| rotation | 0.1 | ecc_euclidean | gradient | 39.5653 ± 20.9995 | 1 / 15 |
| rotation | 0.1 | sift | equalized | 0.4401 ± 0.0031 | 0 / 15 |
| rotation | 0.1 | sift | gradient | 0.6725 ± 0.0030 | 5 / 15 |
| rotation | 0.25 | ecc_affine | equalized | 0.4415 ± 0.0026 | 0 / 15 |
| rotation | 0.25 | ecc_affine | gradient | 2.0126 ± 0.0347 | 5 / 15 |
| rotation | 0.25 | ecc_euclidean | equalized | 0.4172 ± 0.0042 | 0 / 15 |
| rotation | 0.25 | ecc_euclidean | gradient | 2.1479 ± 0.3238 | 5 / 15 |
| rotation | 0.25 | sift | equalized | 0.4192 ± 0.0165 | 0 / 15 |
| rotation | 0.25 | sift | gradient | 0.8130 ± 0.0126 | 5 / 15 |
| rotation | 0.5 | ecc_affine | equalized | 0.4428 ± 0.0035 | 0 / 15 |
| rotation | 0.5 | ecc_affine | gradient | 2.5314 ± 0.0775 | 5 / 15 |
| rotation | 0.5 | ecc_euclidean | equalized | 0.4166 ± 0.0038 | 0 / 15 |
| rotation | 0.5 | ecc_euclidean | gradient | 2.3731 ± 0.2672 | 5 / 15 |
| rotation | 0.5 | sift | equalized | 0.4891 ± 0.0379 | 0 / 15 |
| rotation | 0.5 | sift | gradient | 1.2541 ± 0.0484 | 5 / 15 |
| rotation | 1.0 | ecc_affine | equalized | 0.4341 ± 0.0036 | 0 / 15 |
| rotation | 1.0 | ecc_affine | gradient | 3.2635 ± 0.0426 | 5 / 15 |
| rotation | 1.0 | ecc_euclidean | equalized | 0.4105 ± 0.0025 | 0 / 15 |
| rotation | 1.0 | ecc_euclidean | gradient | 3.0684 ± 0.4040 | 5 / 15 |
| rotation | 1.0 | sift | equalized | 0.4344 ± 0.0069 | 0 / 15 |
| rotation | 1.0 | sift | gradient | 2.0862 ± 0.0904 | 5 / 15 |
| translation | 0.0 | ecc_affine | equalized | 0.4406 ± 0.0000 | 0 / 15 |
| translation | 0.0 | ecc_affine | gradient | 1.5445 ± 0.0000 | 5 / 15 |
| translation | 0.0 | ecc_euclidean | equalized | 0.4232 ± 0.0000 | 0 / 15 |
| translation | 0.0 | ecc_euclidean | gradient | 1.3369 ± 0.0000 | 5 / 15 |
| translation | 0.0 | sift | equalized | 0.4554 ± 0.0000 | 0 / 15 |
| translation | 0.0 | sift | gradient | 0.5154 ± 0.0000 | 5 / 15 |
| translation | 0.25 | ecc_affine | equalized | 0.4482 ± 0.0176 | 0 / 15 |
| translation | 0.25 | ecc_affine | gradient | 1.6864 ± 0.0447 | 5 / 15 |
| translation | 0.25 | ecc_euclidean | equalized | 0.4128 ± 0.0106 | 0 / 15 |
| translation | 0.25 | ecc_euclidean | gradient | 1.3923 ± 0.1602 | 5 / 15 |
| translation | 0.25 | sift | equalized | 0.4453 ± 0.0241 | 0 / 15 |
| translation | 0.25 | sift | gradient | 0.6102 ± 0.0379 | 5 / 15 |
| translation | 0.5 | ecc_affine | equalized | 0.4376 ± 0.0256 | 0 / 15 |
| translation | 0.5 | ecc_affine | gradient | 1.8024 ± 0.0532 | 5 / 15 |
| translation | 0.5 | ecc_euclidean | equalized | 0.4062 ± 0.0240 | 0 / 15 |
| translation | 0.5 | ecc_euclidean | gradient | 1.5251 ± 0.2062 | 5 / 15 |
| translation | 0.5 | sift | equalized | 0.4444 ± 0.0144 | 0 / 15 |
| translation | 0.5 | sift | gradient | 0.6401 ± 0.0705 | 5 / 15 |
| translation | 1.0 | ecc_affine | equalized | 0.4588 ± 0.0305 | 0 / 15 |
| translation | 1.0 | ecc_affine | gradient | 2.1004 ± 0.1097 | 5 / 15 |
| translation | 1.0 | ecc_euclidean | equalized | 0.4281 ± 0.0206 | 0 / 15 |
| translation | 1.0 | ecc_euclidean | gradient | 2.2764 ± 0.0973 | 5 / 15 |
| translation | 1.0 | sift | equalized | 0.4742 ± 0.0615 | 0 / 15 |
| translation | 1.0 | sift | gradient | 0.8443 ± 0.1020 | 5 / 15 |
| translation | 2.0 | ecc_affine | equalized | 0.4515 ± 0.0168 | 0 / 15 |
| translation | 2.0 | ecc_affine | gradient | 19.4155 ± 23.0856 | 3 / 15 |
| translation | 2.0 | ecc_euclidean | equalized | 0.4256 ± 0.0179 | 0 / 15 |
| translation | 2.0 | ecc_euclidean | gradient | 15.4161 ± 17.6538 | 3 / 15 |
| translation | 2.0 | sift | equalized | 0.4503 ± 0.0212 | 0 / 15 |
| translation | 2.0 | sift | gradient | 1.1339 ± 0.0483 | 5 / 15 |
| translation | 4.0 | ecc_affine | equalized | 0.4394 ± 0.0156 | 0 / 15 |
| translation | 4.0 | ecc_affine | gradient | 3.1013 ± 0.1781 | 5 / 15 |
| translation | 4.0 | ecc_euclidean | equalized | 0.4079 ± 0.0128 | 0 / 15 |
| translation | 4.0 | ecc_euclidean | gradient | 3.2404 ± 0.3493 | 5 / 15 |
| translation | 4.0 | sift | equalized | 0.4634 ± 0.0734 | 0 / 15 |
| translation | 4.0 | sift | gradient | 1.8179 ± 0.0920 | 5 / 15 |

Selected before fusion: {"ecc_euclidean": "equalized", "ecc_affine": "equalized", "sift": "equalized"}.
Zero-magnitude results include any intrinsic sample alignment discrepancy.
Full per-exposure matrices, statuses, inliers/correlation, runtime, source hashes
and environment provenance: results/m8/registration.json.
Regenerate: uv run python Evaluation/m8/pilot.py registration
