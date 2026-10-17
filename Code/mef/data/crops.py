"""Fixed evaluation crops, chosen from the input exposures only (AGENTS.md section 7).

The crop locations must be frozen before any fused image exists, so they are a function
of the inputs alone and are written into the manifest. Three kinds, each the window that
maximises a simple, input-only score on a coarse grid:

- highlights: share of near-white pixels (luma >= 0.95) in the brightest exposure;
- shadows: share of near-black pixels (luma <= 0.05) in the darkest exposure;
- texture: mean gradient magnitude of the middle exposure (largest index <= K/2).

Ties go to the first window in raster order. `size` is clipped to the image.
"""

import numpy as np

from .io import luminance

WHITE, BLACK = 0.95, 0.05


def _best_window(score: np.ndarray, size: int, stride: int) -> tuple[int, int]:
    h, w = score.shape
    integral = np.pad(score.astype(np.float64), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    best, where = -1.0, (0, 0)
    for y in range(0, h - size + 1, stride):
        for x in range(0, w - size + 1, stride):
            total = (
                integral[y + size, x + size]
                - integral[y, x + size]
                - integral[y + size, x]
                + integral[y, x]
            )
            if total > best:
                best, where = total, (y, x)
    return where


def select_crops(stack: np.ndarray, size: int = 128) -> dict[str, dict[str, int]]:
    """Return {kind: {"y", "x", "size"}} for a (K, H, W, 3) stack, darkest first."""
    k, h, w = stack.shape[:3]
    size = min(size, h, w)
    stride = max(1, size // 4)
    luma = [luminance(im) for im in stack]
    gy, gx = np.gradient(luma[(k - 1) // 2])
    scores = {
        "highlights": luma[-1] >= WHITE,
        "shadows": luma[0] <= BLACK,
        "texture": np.hypot(gx, gy),
    }
    crops = {}
    for kind, score in scores.items():
        y, x = _best_window(np.asarray(score, np.float64), size, stride)
        crops[kind] = {"y": int(y), "x": int(x), "size": int(size)}
    return crops
