"""OpenCV sanity-check wrapper; never used by the from-scratch implementation."""

import cv2
import numpy as np
from numpy.typing import NDArray

from .mertens import validate_exponents, validate_stack


def merge_mertens(
    stack: NDArray,
    *,
    contrast_weight: float = 1.0,
    saturation_weight: float = 1.0,
    exposure_weight: float = 1.0,
    clip: bool = True,
) -> NDArray:
    """Pass RGB ×255 because 4.14.0 MergeMertens divides by 255 and uses RGB2GRAY.

    Float32 scaled inputs avoid a second byte quantisation. The source's factory
    default exposure exponent is zero; all three exponents are explicit here.
    Thread configuration is a runner responsibility, not a fusion side effect.
    """
    stack = validate_stack(stack)
    validate_exponents(contrast_weight, saturation_weight, exposure_weight)
    merger = cv2.createMergeMertens(contrast_weight, saturation_weight, exposure_weight)
    result = merger.process([np.ascontiguousarray(image * np.float32(255)) for image in stack])
    if clip:
        result = np.clip(result, 0, 1)
    return result.astype(np.float32)
