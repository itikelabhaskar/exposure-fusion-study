"""Scoring fused images.

MEF-SSIM and MEF-SSIMd come from the official MATLAB code (MEFB toolkit, MEF-SSIMd
repository), run under MATLAB or Octave. This package drives that code and parses its
output; it never reimplements those metrics. Laplacian variance, local contrast and
clipping percentages are diagnostics, not quality scores. PSNR and SSIM are computed
only against a genuine reference image (SICE).

May import: mef.data.
"""
