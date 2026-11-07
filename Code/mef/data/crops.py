"""Fixed evaluation crops, chosen from the input exposures only (PROTOCOL.md section 7).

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

import cv2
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


def _windowed(score: np.ndarray, size: int) -> dict:
    y, x, total = _best_window(score, size, max(1, size // 4))
    return {"y": y, "x": x, "size": int(size), "informative": total > 0}


def select_edge_crop(stack: np.ndarray, size: int = 128) -> dict:
    """Seams and halos: the strongest large-scale luminance boundary, input-only.

    Pyramid blending leaves halos where a large bright region meets a large dark one, so
    the score is the gradient magnitude of the middle exposure's luma after a Gaussian
    blur (sigma 4 px), which ignores fine texture and keeps region boundaries.
    """
    k, h, w = stack.shape[:3]
    mid = luminance(stack[(k - 1) // 2]).astype(np.float32)
    smooth = cv2.GaussianBlur(mid, (0, 0), 4.0, borderType=cv2.BORDER_REFLECT_101)
    return _windowed(_gradient(smooth), min(size, h, w))


def _match_to(source: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Map source luma onto target luma by matching their 256-bin CDFs."""
    bins = np.linspace(0, 1, 257)
    s_cdf = np.cumsum(np.histogram(source, bins)[0]) / source.size
    t_cdf = np.cumsum(np.histogram(target, bins)[0]) / target.size
    centres = (bins[:-1] + bins[1:]) / 2
    mapping = np.interp(s_cdf, t_cdf, centres)
    index = np.clip((source * 256).astype(int), 0, 255)
    return mapping[index]


def select_motion_crop(stack: np.ndarray, reference: int, size: int = 128) -> dict:
    """Moving-object boundaries: where an exposure disagrees most with the reference.

    Each other exposure's luma is mapped onto the reference's luma by histogram matching
    (an intensity mapping, input-only); the absolute disagreement is kept where both
    images are well exposed (luma in [0.05, 0.95]), since clipped pixels carry no
    motion evidence, and the maximum over exposures is lightly blurred (sigma 2 px).
    """
    k, h, w = stack.shape[:3]
    ref = luminance(stack[reference])
    score = np.zeros((h, w))
    for i in range(k):
        if i == reference:
            continue
        other = luminance(stack[i])
        valid = (ref > BLACK) & (ref < WHITE) & (other > BLACK) & (other < WHITE)
        score = np.maximum(score, np.abs(_match_to(other, ref) - ref) * valid)
    score = cv2.GaussianBlur(score.astype(np.float32), (0, 0), 2.0)
    return _windowed(score, min(size, h, w))
