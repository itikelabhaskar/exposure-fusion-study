"""The fusion methods a study can name, with their parameters made explicit.

Every method takes a float32 (K, H, W, 3) stack, darkest first, and returns a float32
(H, W, 3) image clipped to [0, 1] (PROTOCOL.md D7). Parameters not given in a config keep
the implementation defaults, which follow the authors' code (Evaluation/m2, Evaluation/m3).
"""

from functools import partial

import numpy as np

from mef.fusion import mertens, reference, spd_mef

METHODS = {
    "mertens": mertens.fuse,
    "spd_baseline": partial(spd_mef.fuse, variant="baseline"),
    "spd_robust": partial(spd_mef.fuse, variant="robust"),
    "merge_mertens": reference.merge_mertens,
}

LABELS = {
    "mertens": "Mertens (ours)",
    "spd_baseline": "SPD-MEF baseline (ours)",
    "spd_robust": "SPD-MEF robust (ours)",
    "merge_mertens": "OpenCV MergeMertens",
}


def fuse(method: str, stack: np.ndarray, params: dict | None = None) -> np.ndarray:
    if method not in METHODS:
        raise ValueError(f"unknown method {method!r}; choose from {sorted(METHODS)}")
    image = METHODS[method](stack, **(params or {}))
    return np.clip(np.asarray(image, np.float32), 0, 1)


def quantize(image: np.ndarray) -> np.ndarray:
    """The RGB8 values the metric will read, back as float32 (mef.data.io.write_image)."""
    eight = np.clip(np.rint(np.asarray(image, np.float64) * 255.0), 0, 255)
    return (eight / 255.0).astype(np.float32)
