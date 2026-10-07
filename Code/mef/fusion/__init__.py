"""The fusion methods under study, as pure functions on arrays.

Mertens et al. (quality maps and Gaussian/Laplacian pyramid blending) and SPD-MEF
(Ma et al. 2017, baseline and robust variants). Also the OpenCV MergeMertens wrapper,
which is a sanity reference only and never the reproduction.

Input is a (K, H, W, 3) float32 stack; output is an (H, W, 3) image. No file I/O and no
dataset knowledge. The Mertens and SPD-MEF modules must not import each other.

May import: no other mef stage.
"""
