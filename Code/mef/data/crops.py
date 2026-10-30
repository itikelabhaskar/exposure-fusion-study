"""Fixed evaluation crops, chosen from the input exposures only (AGENTS.md section 7).

The crop locations must be frozen before any fused image exists, so they are a function
of the inputs alone and are written into the manifest. Three kinds, each the window that
maximises a simple, input-only score on a coarse grid (stride size / 4):

- highlights: where fusion must recover highlight detail: pixels near-white
  (luma >= 0.95) in the brightest exposure, weighted by gradient magnitude in the
  darkest exposure. A blown-out region with no detail anywhere scores zero.
- shadows: the mirror image: near-black (luma <= 0.05) in the darkest exposure,
  weighted by gradient magnitude in the brightest exposure.
- texture: mean gradient magnitude of the middle exposure (index (K - 1) // 2).

Ties go to the first window in raster order. `size` is clipped to the image.
Revised 2026-11-08, before any fused image of ours existed: the first version scored
highlights by near-white share alone, which ties everywhere when the brightest
exposure is mostly saturated (15 of 30 proposed SICE crops landed at the origin).
"""

import numpy as np

from .io import luminance

WHITE, BLACK = 0.95, 0.05


def _best_window(score: np.ndarray, size: int, stride: int) -> tuple[int, int, float]:
    h, w = score.shape
    integral = np.pad(score.astype(np.float64), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    ys = np.arange(0, h - size + 1, stride)
    xs = np.arange(0, w - size + 1, stride)
    totals = (
        integral[np.ix_(ys + size, xs + size)]
        - integral[np.ix_(ys, xs + size)]
        - integral[np.ix_(ys + size, xs)]
        + integral[np.ix_(ys, xs)]
    )
    iy, ix = np.unravel_index(np.argmax(totals), totals.shape)  # first maximum
    return int(ys[iy]), int(xs[ix]), float(totals[iy, ix])


def _gradient(y: np.ndarray) -> np.ndarray:
    gy, gx = np.gradient(np.asarray(y, np.float64))
    return np.hypot(gx, gy)


def select_crops(stack: np.ndarray, size: int = 128) -> dict[str, dict]:
    """Return {kind: {"y", "x", "size", "informative"}} for a (K, H, W, 3) stack.

    `informative` is False when the score is zero everywhere (e.g. no blown-out region
    with detail to recover); the window is then the origin and carries no evidence.
    """
    k, h, w = stack.shape[:3]
    size = min(size, h, w)
    stride = max(1, size // 4)
    dark, mid, bright = (luminance(stack[i]) for i in (0, (k - 1) // 2, k - 1))
    scores = {
        "highlights": (bright >= WHITE) * _gradient(dark),
        "shadows": (dark <= BLACK) * _gradient(bright),
        "texture": _gradient(mid),
    }
    crops = {}
    for kind, score in scores.items():
        y, x, total = _best_window(score, size, stride)
        crops[kind] = {"y": y, "x": x, "size": int(size), "informative": total > 0}
    return crops
