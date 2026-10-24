"""Recover known transforms on deterministic textured synthetic images."""

import cv2
import numpy as np
import pytest

from mef.align import registration
from mef.align.perturb import warp


def texture():
    rng = np.random.default_rng(84)
    gray = cv2.GaussianBlur(rng.random((160, 192), dtype=np.float32), (0, 0), 1.2)
    gray = (gray - gray.min()) / (gray.max() - gray.min())
    return np.repeat(gray[..., None], 3, axis=-1)


@pytest.mark.parametrize("method", ["ecc_euclidean", "ecc_affine", "sift"])
@pytest.mark.parametrize("kind", ["shift", "rotation"])
def test_known_motion_is_recovered_within_half_pixel(method, kind):
    image = texture()
    matrix = np.array([[1, 0, 0.65], [0, 1, -0.4]], np.float64)
    if kind == "rotation":
        matrix = cv2.getRotationMatrix2D((95.5, 79.5), 0.5, 1)
    moving = warp(image, matrix)
    result = registration.estimate(image, moving, method=method, preprocessing="equalized", seed=6)
    assert result["converged"], result["reason"]
    assert (
        registration.endpoint_error(
            result["matrix"], cv2.invertAffineTransform(matrix), image.shape, margin=24
        )
        < 0.5
    )
    if method == "sift":
        assert result["inliers"] >= 4
    else:
        assert result["correlation"] > 0.8
        assert result["iterations"] is None


@pytest.mark.parametrize("method", ["ecc_euclidean", "ecc_affine", "sift"])
def test_blank_input_failure_is_explicit_and_fallback_is_identity(method):
    blank = np.zeros((96, 112, 3), np.float32)
    result = registration.estimate(blank, blank, method=method, preprocessing="gradient", seed=0)
    assert not result["converged"]
    assert result["reason"]
    np.testing.assert_array_equal(result["matrix"], np.eye(2, 3))


def test_endpoint_error_is_in_pixels_and_uses_both_axes():
    identity = np.eye(2, 3)
    shift = identity.copy()
    shift[:, 2] = [3, 4]
    assert registration.endpoint_error(shift, identity, (80, 96, 3), margin=8) == 5
