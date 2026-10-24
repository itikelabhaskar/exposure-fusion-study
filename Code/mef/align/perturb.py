"""Seeded forward transforms and explicit interpolation controls on RGB arrays."""

import cv2
import numpy as np

TRANSLATIONS = (0.0, 0.25, 0.5, 1.0, 2.0, 4.0)
ROTATIONS = (0.0, 0.1, 0.25, 0.5, 1.0)


def transforms(shape, *, magnitude, kind, seed, reference, control=False):
    """Return (K,2,3) original-to-perturbed transforms, preserving reference."""
    if len(shape) != 4 or shape[-1] != 3 or min(shape) < 1:
        raise ValueError("expected (K,H,W,3) shape")
    k, h, w, _ = shape
    if not 0 <= reference < k or k < 2:
        raise ValueError("reference must identify one of at least two exposures")
    if not np.isfinite(magnitude) or magnitude < 0 or kind not in ("translation", "rotation"):
        raise ValueError("invalid transform kind or magnitude")
    rng = np.random.default_rng(seed)
    matrices = np.repeat(np.eye(2, 3)[None], k, axis=0)
    for index in range(k):
        if index == reference:
            continue
        direction = rng.uniform(0, 2 * np.pi)
        sign = rng.choice([-1, 1])
        if kind == "translation":
            matrices[index, :, 2] = magnitude * np.array([np.cos(direction), np.sin(direction)])
        elif magnitude != 0:
            matrices[index] = cv2.getRotationMatrix2D(
                ((w - 1) / 2, (h - 1) / 2), float(sign * magnitude), 1
            )
    if control:
        first = next(i for i in range(k) if i != reference)
        matrices[:] = matrices[first].copy()
    return matrices


def warp(image, matrix):
    """Bilinear forward warp, reflect101 border; identity never resamples."""
    image = np.asarray(image)
    matrix = np.asarray(matrix, dtype=np.float64)
    if image.ndim != 3 or image.shape[-1] != 3 or image.dtype != np.float32:
        raise ValueError("expected float32 HxWx3 image")
    if matrix.shape != (2, 3) or not np.isfinite(matrix).all() or not np.isfinite(image).all():
        raise ValueError("finite image and 2x3 transform required")
    if np.array_equal(matrix, np.eye(2, 3)):
        return image.copy()
    return cv2.warpAffine(
        image,
        matrix,
        (image.shape[1], image.shape[0]),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REFLECT_101,
    )


def apply(stack, matrices):
    """Apply one explicit forward transform per exposure; never change inputs."""
    stack = np.asarray(stack)
    if stack.ndim != 4 or np.shape(matrices) != (len(stack), 2, 3):
        raise ValueError("one 2x3 matrix required per exposure")
    return np.stack([warp(image, matrix) for image, matrix in zip(stack, matrices, strict=True)])


def crop(array, margin):
    """Crop the same border from HxWx3 or KxHxWx3 arrays."""
    if array.ndim not in (3, 4) or not isinstance(margin, int) or margin < 0:
        raise ValueError("expected image/stack and nonnegative integer margin")
    h, w = array.shape[-3:-1]
    if 2 * margin >= min(h, w):
        raise ValueError("margin removes the entire image")
    return array[..., margin : h - margin, margin : w - margin, :].copy()
