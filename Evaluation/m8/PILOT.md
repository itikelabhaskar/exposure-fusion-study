# Deviation from the aligned fusion — single-sample pilot

PSNR/SSIM are deviation from the aligned fusion, never quality. Means ± sample
SD over five seeds; failures retained with identity fallback. Laplacian variance
is a diagnostic only. Control is brought back to the original coordinate frame.

| Kind | Magnitude | Arm | Deviation PSNR dB | Deviation SSIM | Laplacian variance diagnostic | Failed registrations |
|---|---:|---|---:|---:|---:|---:|
| rotation | 0.0 | control | inf ± NA (exact match present) | 1.00000 ± 0.00000 | 0.02116 ± 0.00000 | 0 |
| rotation | 0.0 | ecc | 30.37238 ± 0.00000 | 0.95462 ± 0.00000 | 0.01199 ± 0.00000 | 0 |
| rotation | 0.0 | feature | 31.06190 ± 0.00000 | 0.96111 ± 0.00000 | 0.01224 ± 0.00000 | 0 |
| rotation | 0.0 | unregistered | inf ± NA (exact match present) | 1.00000 ± 0.00000 | 0.02116 ± 0.00000 | 0 |
| rotation | 0.1 | control | 32.15787 ± 0.00032 | 0.95990 ± 0.00001 | 0.00676 ± 0.00000 | 0 |
| rotation | 0.1 | ecc | 29.66390 ± 0.42471 | 0.94513 ± 0.00624 | 0.01039 ± 0.00015 | 0 |
| rotation | 0.1 | feature | 29.87058 ± 0.44964 | 0.94715 ± 0.00635 | 0.01028 ± 0.00022 | 0 |
| rotation | 0.1 | unregistered | 32.27542 ± 0.05941 | 0.97275 ± 0.00040 | 0.01403 ± 0.00011 | 0 |
| rotation | 0.25 | control | 31.84955 ± 0.01192 | 0.95527 ± 0.00006 | 0.00648 ± 0.00001 | 0 |
| rotation | 0.25 | ecc | 29.69072 ± 0.05873 | 0.94536 ± 0.00036 | 0.01042 ± 0.00006 | 0 |
| rotation | 0.25 | feature | 29.99175 ± 0.05842 | 0.94854 ± 0.00045 | 0.01040 ± 0.00004 | 0 |
| rotation | 0.25 | unregistered | 25.75655 ± 0.00576 | 0.88433 ± 0.00015 | 0.01419 ± 0.00006 | 0 |
| rotation | 0.5 | control | 31.89129 ± 0.02055 | 0.95419 ± 0.00014 | 0.00663 ± 0.00002 | 0 |
| rotation | 0.5 | ecc | 29.65538 ± 0.03288 | 0.94485 ± 0.00071 | 0.01039 ± 0.00008 | 0 |
| rotation | 0.5 | feature | 29.87371 ± 0.17076 | 0.94678 ± 0.00166 | 0.01043 ± 0.00010 | 0 |
| rotation | 0.5 | unregistered | 22.42535 ± 0.03674 | 0.78089 ± 0.00105 | 0.01467 ± 0.00034 | 0 |
| rotation | 1.0 | control | 32.14235 ± 0.02343 | 0.95706 ± 0.00003 | 0.00711 ± 0.00003 | 0 |
| rotation | 1.0 | ecc | 29.73711 ± 0.03382 | 0.94574 ± 0.00038 | 0.01047 ± 0.00002 | 0 |
| rotation | 1.0 | feature | 30.06551 ± 0.11012 | 0.94927 ± 0.00138 | 0.01050 ± 0.00004 | 0 |
| rotation | 1.0 | unregistered | 19.88115 ± 0.07657 | 0.68714 ± 0.00245 | 0.01591 ± 0.00014 | 0 |
| translation | 0.0 | control | inf ± NA (exact match present) | 1.00000 ± 0.00000 | 0.02116 ± 0.00000 | 0 |
| translation | 0.0 | ecc | 30.37238 ± 0.00000 | 0.95462 ± 0.00000 | 0.01199 ± 0.00000 | 0 |
| translation | 0.0 | feature | 31.06190 ± 0.00000 | 0.96111 ± 0.00000 | 0.01224 ± 0.00000 | 0 |
| translation | 0.0 | unregistered | inf ± NA (exact match present) | 1.00000 ± 0.00000 | 0.02116 ± 0.00000 | 0 |
| translation | 0.25 | control | 33.67002 ± 0.41266 | 0.97125 ± 0.00283 | 0.00766 ± 0.00072 | 0 |
| translation | 0.25 | ecc | 30.63946 ± 0.48387 | 0.95607 ± 0.00587 | 0.01103 ± 0.00034 | 0 |
| translation | 0.25 | feature | 30.79959 ± 0.43218 | 0.95748 ± 0.00524 | 0.01096 ± 0.00032 | 0 |
| translation | 0.25 | unregistered | 36.40534 ± 0.19835 | 0.98909 ± 0.00057 | 0.01529 ± 0.00030 | 0 |
| translation | 0.5 | control | 30.67339 ± 0.46907 | 0.93949 ± 0.00686 | 0.00446 ± 0.00085 | 0 |
| translation | 0.5 | ecc | 29.87628 ± 0.45927 | 0.94761 ± 0.00621 | 0.01046 ± 0.00051 | 0 |
| translation | 0.5 | feature | 30.08755 ± 0.54557 | 0.94938 ± 0.00716 | 0.01045 ± 0.00053 | 0 |
| translation | 0.5 | unregistered | 31.06585 ± 0.24691 | 0.96163 ± 0.00207 | 0.01277 ± 0.00064 | 0 |
| translation | 1.0 | control | 32.81281 ± 2.42333 | 0.96052 ± 0.01585 | 0.00720 ± 0.00289 | 0 |
| translation | 1.0 | ecc | 29.51708 ± 0.53088 | 0.94322 ± 0.00776 | 0.01065 ± 0.00070 | 0 |
| translation | 1.0 | feature | 29.86956 ± 0.56975 | 0.94718 ± 0.00760 | 0.01061 ± 0.00071 | 0 |
| translation | 1.0 | unregistered | 25.70315 ± 0.27831 | 0.87542 ± 0.00590 | 0.01528 ± 0.00225 | 0 |
| translation | 2.0 | control | 33.34842 ± 1.50045 | 0.96721 ± 0.01296 | 0.00811 ± 0.00196 | 0 |
| translation | 2.0 | ecc | 29.72082 ± 0.51230 | 0.94585 ± 0.00658 | 0.01070 ± 0.00029 | 0 |
| translation | 2.0 | feature | 30.05219 ± 0.34774 | 0.94931 ± 0.00453 | 0.01052 ± 0.00029 | 0 |
| translation | 2.0 | unregistered | 22.22244 ± 0.27312 | 0.75223 ± 0.01375 | 0.01624 ± 0.00171 | 0 |
| translation | 4.0 | control | 31.94683 ± 1.75268 | 0.95349 ± 0.01521 | 0.00599 ± 0.00223 | 0 |
| translation | 4.0 | ecc | 29.82174 ± 0.51922 | 0.94702 ± 0.00635 | 0.01056 ± 0.00046 | 0 |
| translation | 4.0 | feature | 30.03498 ± 0.52000 | 0.94903 ± 0.00624 | 0.01066 ± 0.00043 | 0 |
| translation | 4.0 | unregistered | 19.84354 ± 0.17954 | 0.65860 ± 0.02055 | 0.01683 ± 0.00186 | 0 |

Baseline Laplacian variance diagnostic: 0.021155224707200812.

Fixed example rule: first seed, maximum translation/rotation, all arms; no output selection.
![Translation: fixed 100% input-selected crops](figures/translation.png)
![Rotation: fixed 100% input-selected crops](figures/rotation.png)

Every crop is 64x64 source pixels and 64x64 PNG pixels. Overviews alone are resized.
Raw arrays, full transforms, runtimes, definitions and provenance: results/m8/fusion.json
and examples.npz. Configuration: pilot.toml. Default cue/depth parameters unchanged.
Regenerate: uv run python Evaluation/m8/fusion_pilot.py
