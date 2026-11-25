# Native implementation agreement

Raw exported arrays, data_range=1. PSNR measures implementation agreement, not quality.
MATLAB primary; Octave approximate CDF shim; JPEG lossy secondary.

| Runtime | Variant | Array | Max absolute error | PSNR dB |
|---|---|---|---:|---:|
| matlab | baseline | fused | 8.37699596e-08 | 156.814423 |
| matlab | baseline | local_mean | 2.68561442e-08 | 161.191707 |
| matlab | baseline | sigma | 2.78775199e-08 | 167.759919 |
| matlab | robust | fused | 8.33314186e-06 | 142.049763 |
| matlab | robust | local_mean | 2.68561442e-08 | 163.410194 |
| matlab | robust | sigma | 4.81037918e-08 | 168.880731 |
| matlab | robust | extended | 2.96854505e-08 | 161.994258 |
| matlab | robust | structural | 0 | inf |
| matlab | robust | intensity | 0 | inf |
| matlab | robust | consistency | 0 | inf |
| matlab | robust | mean_weights | 1.96438432e-08 | 164.047437 |
| matlab | robust | structure_weights | 4.27029409e-07 | 148.701645 |
| matlab | robust | strength | 1.74968244e-06 | 137.665132 |
| octave | baseline | fused | 8.37699603e-08 | 156.814423 |
| octave | baseline | local_mean | 2.68561438e-08 | 161.191707 |
| octave | baseline | sigma | 4.47034836e-08 | 167.639455 |
| octave | robust | fused | 0.0164104005 | 61.849184 |
| octave | robust | local_mean | 0.0239414284 | 54.829949 |
| octave | robust | sigma | 0.0139908405 | 65.979418 |
| octave | robust | extended | 0.0745098039 | 52.446731 |
| octave | robust | structural | 0 | inf |
| octave | robust | intensity | 1 | 28.493237 |
| octave | robust | consistency | 1 | 36.646471 |
| octave | robust | mean_weights | 0.44626648 | 46.431666 |
| octave | robust | structure_weights | 0.514348154 | 49.278630 |
| octave | robust | strength | 0.508889778 | 34.763820 |
| lossy_secondary | robust | JPEG | 0.0615852759 | 56.044499 |

Primary fused >=60 dB target: PASS.
Exact native histogram probe max error: 0.0.
Native disk footprint checks: {"11": true, "21": true, "31": true}.
Full statuses, native versions, times, hashes and arrays: results/m3/comparison.json
and comparison_arrays.npz. Regenerate: uv run python Evaluation/m3/compare_reference.py
