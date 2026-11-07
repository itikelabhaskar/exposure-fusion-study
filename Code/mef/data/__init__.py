"""Exposure stacks: image I/O, dataset manifests and loaders (MEFB, SICE, DeghostingIQA).

Owns the conversion from files on disk to the in-memory convention every other stage
assumes (the study protocol): float32 RGB in [0, 1], shape (K, H, W, 3), exposures
ordered darkest to brightest. OpenCV's BGR order must not leak out of this package.

May import: no other mef stage.
"""
