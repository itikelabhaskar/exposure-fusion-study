"""Diagnostics: descriptive measurements, NOT quality scores (PROTOCOL.md section 7).

Never rank methods by these. Definitions are frozen here before M6 and must not change
after results exist. All are computed on a float RGB image in [0, 1], shape (H, W, 3),
in float64, on Rec. 601 luma Y = 0.2989 R + 0.5870 G + 0.1140 B (MATLAB rgb2gray).

- laplacian_variance: variance over all pixels of the 3x3 Laplacian
  [[0, 1, 0], [1, -4, 1], [0, 1, 0]] applied to Y, borders by reflect-101 (OpenCV
  default). Higher means more fine detail (or noise).
- local_contrast: mean over all pixels of the local standard deviation of Y in a 7x7
  box window, sqrt(max(E[Y^2] - E[Y]^2, 0)), borders by reflect-101.
- near_black_pct / near_white_pct: percentage of pixels with Y <= 0.02 / Y >= 0.98
  (about 5/255 from either end).

`diagnose` returns all four. With crops ({kind: {"y", "x", "size"}} from the manifest)
it also returns each measure per crop as "<measure>@<kind>".
"""

import cv2
import numpy as np

LAPLACIAN = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], np.float64)
WINDOW = 7
BLACK, WHITE = 0.02, 0.98
_LUMA = np.array([0.2989, 0.5870, 0.1140])


def _luma(image: np.ndarray) -> np.ndarray:
    image = np.asarray(image, np.float64)
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("expected an (H, W, 3) RGB image")
    return image @ _LUMA


def laplacian_variance(image: np.ndarray) -> float:
    y = _luma(image)
    return float(cv2.filter2D(y, cv2.CV_64F, LAPLACIAN, borderType=cv2.BORDER_REFLECT_101).var())


def local_contrast(image: np.ndarray) -> float:
    y = _luma(image)
    kw = {"ksize": (WINDOW, WINDOW), "borderType": cv2.BORDER_REFLECT_101}
    mean = cv2.blur(y, **kw)
    mean_sq = cv2.blur(y * y, **kw)
    return float(np.sqrt(np.maximum(mean_sq - mean * mean, 0.0)).mean())


def clipping(image: np.ndarray) -> tuple[float, float]:
    """(near_black_pct, near_white_pct)."""
    y = _luma(image)
    return float(100.0 * (y <= BLACK).mean()), float(100.0 * (y >= WHITE).mean())


def _all(image: np.ndarray) -> dict[str, float]:
    black, white = clipping(image)
    return {
        "laplacian_variance": laplacian_variance(image),
        "local_contrast": local_contrast(image),
        "near_black_pct": black,
        "near_white_pct": white,
    }


def diagnose(image: np.ndarray, crops: dict[str, dict[str, int]] | None = None) -> dict:
    out = _all(image)
    for kind, c in (crops or {}).items():
        patch = image[c["y"] : c["y"] + c["size"], c["x"] : c["x"] + c["size"]]
        out.update({f"{k}@{kind}": v for k, v in _all(patch).items()})
    return out
