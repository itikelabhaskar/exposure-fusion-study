"""Separable binomial pyramids, independently implemented without OpenCV pyramids.

Depth always counts total levels, including the original and the coarse residual.
Floating input dtype is preserved; filtering and reconstruction accumulate in float64.
"""

from collections.abc import Sequence
from typing import Literal

import numpy as np
from numpy.typing import NDArray
from scipy.ndimage import correlate1d

Border = Literal["symmetric", "reflect101", "replicate"]
Expansion = Literal["author", "opencv"]
KERNEL = (0.0625, 0.25, 0.375, 0.25, 0.0625)
_MODES = {"symmetric": "reflect", "reflect101": "mirror", "replicate": "nearest"}


def _image(image: NDArray) -> NDArray:
    array = np.asarray(image)
    if array.ndim not in (2, 3) or any(n == 0 for n in array.shape):
        raise ValueError("expected nonempty HxW or HxWxC array")
    if array.dtype not in (np.dtype("float32"), np.dtype("float64")):
        raise TypeError("pyramids require float32 or float64")
    if not np.isfinite(array).all():
        raise ValueError("pyramid input must be finite")
    return array


def _kernel(kernel: Sequence[float]) -> NDArray:
    coefficients = np.asarray(kernel, dtype=np.float64)
    if (
        coefficients.shape != (5,)
        or not np.isfinite(coefficients).all()
        or np.any(coefficients < 0)
        or not np.allclose(coefficients, coefficients[::-1], rtol=0, atol=1e-15)
        or not np.isclose(coefficients.sum(), 1, rtol=0, atol=1e-15)
    ):
        raise ValueError("kernel must contain five symmetric nonnegative taps summing to one")
    return coefficients


def _filter(image: NDArray, kernel: NDArray, mode: str) -> NDArray:
    # MATLAB imfilter uses correlation; these kernels are symmetric.
    work = correlate1d(image.astype(np.float64), kernel, axis=1, mode=mode, cval=0)
    return correlate1d(work, kernel, axis=0, mode=mode, cval=0)


def default_levels(shape: Sequence[int], *, rule: Literal["author", "opencv"] = "author") -> int:
    """Author rule: floor(log2(min dimension)); OpenCV has one additional level."""
    if len(shape) < 2 or min(shape[:2]) < 1:
        raise ValueError("positive spatial dimensions required")
    if rule not in ("author", "opencv"):
        raise ValueError("unknown depth rule")
    reductions = int(min(shape[:2])).bit_length() - 1
    return max(1, reductions + (rule == "opencv"))


def _depth(levels: int | None, shape: Sequence[int]) -> int:
    if levels is None:
        return default_levels(shape)
    maximum = (int(min(shape[:2])) - 1).bit_length() + 1
    if isinstance(levels, bool) or not isinstance(levels, (int, np.integer)):
        raise ValueError("levels must be an integer")
    if not 1 <= levels <= maximum:
        raise ValueError("levels exceed the spatially meaningful range")
    return int(levels)


def reduce(
    image: NDArray, *, kernel: Sequence[float] = KERNEL, border: Border = "symmetric"
) -> NDArray:
    """Low-pass then retain zero-based even samples; odd sizes round upward."""
    image = _image(image)
    if border not in _MODES:
        raise ValueError("unknown reduction border")
    result = _filter(image, _kernel(kernel), _MODES[border])[::2, ::2]
    return result.astype(image.dtype)


def expand(
    image: NDArray,
    shape: Sequence[int],
    *,
    kernel: Sequence[float] = KERNEL,
    mode: Expansion = "author",
) -> NDArray:
    """Zero insertion and binomial interpolation, cropped to the parent shape.

    author: replicate-pad the coarse image, insert zeros, filter with zero padding,
    then remove the two-pixel padding. opencv: reflect101 on the full 2H x 2W
    zero-inserted grid, then crop. Supports parent sizes 2n and 2n-1 only.
    """
    image = _image(image)
    coefficients = _kernel(kernel)
    if len(shape) < 2 or any(
        t not in (2 * n, 2 * n - 1) for t, n in zip(shape[:2], image.shape[:2], strict=True)
    ):
        raise ValueError("target dimensions must be twice the coarse size or one less")
    height, width = int(shape[0]), int(shape[1])
    if mode == "author":
        padding = [(1, 1), (1, 1)] + ([(0, 0)] if image.ndim == 3 else [])
        coarse = np.pad(image.astype(np.float64), padding, mode="edge")
        inserted = np.zeros((2 * coarse.shape[0], 2 * coarse.shape[1], *image.shape[2:]))
        inserted[::2, ::2] = coarse * 4
        result = _filter(inserted, coefficients, "constant")[2 : 2 + height, 2 : 2 + width]
    elif mode == "opencv":
        inserted = np.zeros((2 * image.shape[0], 2 * image.shape[1], *image.shape[2:]))
        inserted[::2, ::2] = image.astype(np.float64) * 4
        result = _filter(inserted, coefficients, "mirror")[:height, :width]
    else:
        raise ValueError("unknown expansion mode")
    return result.astype(image.dtype)


def gaussian_pyramid(
    image: NDArray,
    levels: int | None = None,
    *,
    kernel: Sequence[float] = KERNEL,
    border: Border = "symmetric",
) -> list[NDArray]:
    """Build a Gaussian pyramid with explicit total-level depth."""
    image = _image(image)
    _kernel(kernel)
    if border not in _MODES:
        raise ValueError("unknown reduction border")
    count = _depth(levels, image.shape)
    pyramid = [image.copy()]
    for _ in range(count - 1):
        pyramid.append(reduce(pyramid[-1], kernel=kernel, border=border))
    return pyramid


def laplacian_pyramid(
    image: NDArray,
    levels: int | None = None,
    *,
    kernel: Sequence[float] = KERNEL,
    border: Border = "symmetric",
    expansion: Expansion = "author",
) -> list[NDArray]:
    """Band-pass differences plus the residual, with float64 subtraction."""
    image = _image(image)
    if expansion not in ("author", "opencv"):
        raise ValueError("unknown expansion mode")
    gaussian = gaussian_pyramid(image.astype(np.float64), levels, kernel=kernel, border=border)
    pyramid = [
        (fine - expand(coarse, fine.shape, kernel=kernel, mode=expansion)).astype(image.dtype)
        for fine, coarse in zip(gaussian[:-1], gaussian[1:], strict=True)
    ]
    return [*pyramid, gaussian[-1].astype(image.dtype)]


def reconstruct(
    pyramid: Sequence[NDArray],
    *,
    kernel: Sequence[float] = KERNEL,
    expansion: Expansion = "author",
) -> NDArray:
    """Collapse a Laplacian pyramid; the first level determines output dtype."""
    if not pyramid:
        raise ValueError("pyramid must contain at least one level")
    arrays = [_image(level) for level in pyramid]
    _kernel(kernel)
    if expansion not in ("author", "opencv"):
        raise ValueError("unknown expansion mode")
    result = arrays[-1].astype(np.float64)
    for fine in reversed(arrays[:-1]):
        if fine.shape[2:] != result.shape[2:]:
            raise ValueError("inconsistent channel dimensions")
        result = fine.astype(np.float64) + expand(result, fine.shape, kernel=kernel, mode=expansion)
    return result.astype(arrays[0].dtype)
