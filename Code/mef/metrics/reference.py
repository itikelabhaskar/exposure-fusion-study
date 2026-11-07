"""PSNR and SSIM against a genuine reference image, and only that (PROTOCOL.md section 7).

These are not no-reference MEF scores. The API makes misuse hard: they take a
`Reference`, which must name where the image came from, never a bare array. In this
project the only genuine references are SICE's per-scene reference images, which were
themselves chosen from 13 existing fusion/HDR methods' outputs (Cai et al. 2018), so
these numbers measure agreement with that chosen output and must be reported that way.

Definitions (fixed):
- psnr: on RGB in [0, 1], data_range 1, over all pixels and channels.
- ssim: Wang et al. 2004 settings on Rec. 601 luma: 11x11 Gaussian window, sigma 1.5,
  K1 = 0.01, K2 = 0.03, population covariance, data_range 1.
Both images must already be at the same resolution (mef.data.resize, decision D4).
"""

from dataclasses import dataclass

import numpy as np
from skimage.metrics import peak_signal_noise_ratio, structural_similarity

_LUMA = np.array([0.2989, 0.5870, 0.1140])


@dataclass(frozen=True)
class Reference:
    image: np.ndarray  # (H, W, 3) float RGB in [0, 1]
    source: str  # e.g. "SICE Part1 scene 12 Label"

    def __post_init__(self):
        if not self.source.strip():
            raise ValueError("a Reference must name its source")
        if self.image.ndim != 3 or self.image.shape[2] != 3:
            raise ValueError("reference must be (H, W, 3) RGB")


def _check(image: np.ndarray, reference: Reference) -> None:
    if not isinstance(reference, Reference):
        raise TypeError("PSNR/SSIM require a mef.metrics.reference.Reference, not an array")
    if image.shape != reference.image.shape:
        raise ValueError(f"shape {image.shape} != reference {reference.image.shape}")


def psnr(image: np.ndarray, reference: Reference) -> float:
    _check(image, reference)
    return float(
        peak_signal_noise_ratio(
            np.asarray(reference.image, np.float64), np.asarray(image, np.float64), data_range=1.0
        )
    )


def ssim(image: np.ndarray, reference: Reference) -> float:
    _check(image, reference)
    return float(
        structural_similarity(
            np.asarray(reference.image, np.float64) @ _LUMA,
            np.asarray(image, np.float64) @ _LUMA,
            data_range=1.0,
            gaussian_weights=True,
            sigma=1.5,
            use_sample_covariance=False,
        )
    )
