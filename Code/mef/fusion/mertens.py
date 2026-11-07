"""Classical exposure fusion: explicit cues, normalisation and pyramid blending.

Inputs are float32 RGB (K,H,W,3), nominally darkest to brightest. No I/O or
registration occurs here. Defaults follow the author code, where the paper is silent.
See Evaluation/m2/NOTES.md for source lines and the alternative OpenCV conventions.
"""

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray
from scipy.ndimage import correlate

from .pyramid import (
    KERNEL,
    Border,
    Expansion,
    gaussian_pyramid,
    laplacian_pyramid,
    reconstruct,
)

# Octave rgb2gray's documented YIQ coefficients; callers may provide MATLAB's
# recorded basis response or OpenCV's (0.299, 0.587, 0.114) explicitly.
GRAY_WEIGHTS = (0.298936, 0.587043, 0.114021)


def validate_stack(stack: NDArray) -> NDArray:
    """Enforce the shared array boundary without modifying or copying input."""
    array = np.asarray(stack)
    if array.ndim != 4 or array.shape[-1] != 3 or any(n == 0 for n in array.shape):
        raise ValueError("expected a nonempty (K,H,W,3) RGB stack")
    if array.dtype != np.float32:
        raise TypeError("stack must be float32 RGB")
    if not np.isfinite(array).all() or np.any(array < 0) or np.any(array > 1):
        raise ValueError("stack must be finite and in [0,1]")
    return array


def validate_exponents(
    contrast_weight: float, saturation_weight: float, exposure_weight: float
) -> None:
    if any(
        not np.isfinite(w) or w < 0 for w in (contrast_weight, saturation_weight, exposure_weight)
    ):
        raise ValueError("cue exponents must be finite and nonnegative")


def _quality_maps(
    stack: NDArray,
    *,
    sigma: float,
    grayscale_weights: Sequence[float],
    contrast_border: Border,
    saturation_scale: float,
) -> dict[str, NDArray]:
    if not np.isfinite(sigma) or sigma <= 0:
        raise ValueError("sigma must be finite and positive")
    if not np.isfinite(saturation_scale) or saturation_scale <= 0:
        raise ValueError("saturation scale must be finite and positive")
    coefficients = np.asarray(grayscale_weights, dtype=np.float64)
    if (
        coefficients.shape != (3,)
        or not np.isfinite(coefficients).all()
        or np.any(coefficients < 0)
        or not np.isclose(coefficients.sum(), 1, rtol=0, atol=1e-6)
    ):
        raise ValueError("three nonnegative grayscale coefficients summing to one required")
    modes = {"replicate": "nearest", "symmetric": "reflect", "reflect101": "mirror"}
    if contrast_border not in modes:
        raise ValueError("unknown contrast border")
    image = stack.astype(np.float64)
    gray = np.sum(image * coefficients, axis=-1, dtype=np.float64)
    stencil = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], dtype=np.float64)
    contrast = np.stack([np.abs(correlate(g, stencil, mode=modes[contrast_border])) for g in gray])
    mean = np.sum(image, axis=-1, dtype=np.float64) / 3
    saturation = np.sqrt(np.sum((image - mean[..., None]) ** 2, axis=-1) / 3)
    exposedness = np.prod(np.exp(-0.5 * (image - 0.5) ** 2 / sigma**2), axis=-1)
    return {
        "contrast": contrast,
        "saturation": saturation * saturation_scale,
        "exposedness": exposedness,
    }


def quality_maps(
    stack: NDArray,
    *,
    sigma: float = 0.2,
    grayscale_weights: Sequence[float] = GRAY_WEIGHTS,
    contrast_border: Border = "replicate",
    saturation_scale: float = 1.0,
) -> dict[str, NDArray]:
    """Return each unexponentiated cue, float32 arrays of shape (K,H,W)."""
    stack = validate_stack(stack)
    maps = _quality_maps(
        stack,
        sigma=sigma,
        grayscale_weights=grayscale_weights,
        contrast_border=contrast_border,
        saturation_scale=saturation_scale,
    )
    return {name: array.astype(np.float32) for name, array in maps.items()}


def normalized_weights(
    stack: NDArray,
    *,
    contrast_weight: float = 1.0,
    saturation_weight: float = 1.0,
    exposure_weight: float = 1.0,
    sigma: float = 0.2,
    epsilon: float = 1e-12,
    grayscale_weights: Sequence[float] = GRAY_WEIGHTS,
    contrast_border: Border = "replicate",
    saturation_scale: float = 1.0,
) -> NDArray:
    """Multiply enabled cues, add epsilon per exposure, normalise over K.

    Compute products and denominators in float64. Zero exponents skip a cue
    explicitly, including zero-valued cues. The returned weights are float32.
    """
    stack = validate_stack(stack)
    validate_exponents(contrast_weight, saturation_weight, exposure_weight)
    if not np.isfinite(epsilon) or epsilon <= 0:
        raise ValueError("epsilon must be finite and positive")
    maps = _quality_maps(
        stack,
        sigma=sigma,
        grayscale_weights=grayscale_weights,
        contrast_border=contrast_border,
        saturation_scale=saturation_scale,
    )
    weights = np.ones(stack.shape[:3], dtype=np.float64)
    for name, exponent in zip(
        ("contrast", "saturation", "exposedness"),
        (contrast_weight, saturation_weight, exposure_weight),
        strict=True,
    ):
        if exponent > 0:
            weights *= maps[name] ** exponent
    weights += epsilon
    weights /= np.sum(weights, axis=0, dtype=np.float64)
    return weights.astype(np.float32)


def blend_pyramids(
    image_pyramids: Sequence[Sequence[NDArray]],
    weights: NDArray,
    *,
    kernel: Sequence[float] = KERNEL,
    pyramid_border: Border = "symmetric",
    expansion: Expansion = "author",
    clip: bool = True,
) -> NDArray:
    """Blend cached image pyramids (also supports paper-style init/update timing)."""
    weights = np.asarray(weights)
    if not image_pyramids or weights.ndim != 3 or len(image_pyramids) != weights.shape[0]:
        raise ValueError("weights must have shape (K,H,W) matching the image pyramids")
    if not np.isfinite(weights).all() or np.any(weights < 0):
        raise ValueError("weights must be finite and nonnegative")
    if not np.allclose(np.sum(weights, axis=0, dtype=np.float64), 1, rtol=0, atol=1e-6):
        raise ValueError("weights must sum to one across exposures")
    levels = len(image_pyramids[0])
    if levels < 1 or any(len(pyramid) != levels for pyramid in image_pyramids):
        raise ValueError("image pyramids must have the same nonzero depth")
    fused = [np.zeros_like(level, dtype=np.float64) for level in image_pyramids[0]]
    for pyramid, weight in zip(image_pyramids, weights, strict=True):
        if pyramid[0].shape != (*weights.shape[1:], 3):
            raise ValueError("image and weight spatial shapes must agree")
        wp = gaussian_pyramid(
            weight.astype(np.float64), levels, kernel=kernel, border=pyramid_border
        )
        for level, (image, w) in enumerate(zip(pyramid, wp, strict=True)):
            if image.shape != fused[level].shape or not np.isfinite(image).all():
                raise ValueError("inconsistent or nonfinite pyramid level")
            fused[level] += image.astype(np.float64) * w[..., None]
    result = reconstruct(fused, kernel=kernel, expansion=expansion)
    if clip:
        result = np.clip(result, 0, 1)
    return result.astype(np.float32)


def blend(
    stack: NDArray,
    weights: NDArray,
    *,
    levels: int | None = None,
    kernel: Sequence[float] = KERNEL,
    pyramid_border: Border = "symmetric",
    expansion: Expansion = "author",
    clip: bool = True,
) -> NDArray:
    """Blend normalised weights with independent Laplacian image pyramids."""
    stack = validate_stack(stack)
    if np.shape(weights) != stack.shape[:3]:
        raise ValueError("weights must have shape (K,H,W) matching stack")
    pyramids = [
        laplacian_pyramid(
            image.astype(np.float64),
            levels,
            kernel=kernel,
            border=pyramid_border,
            expansion=expansion,
        )
        for image in stack
    ]
    return blend_pyramids(
        pyramids,
        weights,
        kernel=kernel,
        pyramid_border=pyramid_border,
        expansion=expansion,
        clip=clip,
    )


def fuse(
    stack: NDArray,
    *,
    contrast_weight: float = 1.0,
    saturation_weight: float = 1.0,
    exposure_weight: float = 1.0,
    sigma: float = 0.2,
    epsilon: float = 1e-12,
    levels: int | None = None,
    grayscale_weights: Sequence[float] = GRAY_WEIGHTS,
    contrast_border: Border = "replicate",
    saturation_scale: float = 1.0,
    kernel: Sequence[float] = KERNEL,
    pyramid_border: Border = "symmetric",
    expansion: Expansion = "author",
    clip: bool = True,
) -> NDArray:
    """Fuse an RGB exposure bracket into a display-ready float32 RGB image.

    clip=False is a deliberate raw-reconstruction validation mode: its result
    can exceed [0,1], just as the author and OpenCV implementations can.
    """
    weights = normalized_weights(
        stack,
        contrast_weight=contrast_weight,
        saturation_weight=saturation_weight,
        exposure_weight=exposure_weight,
        sigma=sigma,
        epsilon=epsilon,
        grayscale_weights=grayscale_weights,
        contrast_border=contrast_border,
        saturation_scale=saturation_scale,
    )
    return blend(
        stack,
        weights,
        levels=levels,
        kernel=kernel,
        pyramid_border=pyramid_border,
        expansion=expansion,
        clip=clip,
    )
