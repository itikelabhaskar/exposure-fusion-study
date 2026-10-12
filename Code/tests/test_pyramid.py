"""Synthetic reconstruction and independent library kernel/boundary checks."""

import cv2
import numpy as np
import pytest

from mef.fusion.pyramid import (
    default_levels,
    expand,
    gaussian_pyramid,
    laplacian_pyramid,
    reconstruct,
    reduce,
)


@pytest.mark.parametrize("shape", [(32, 48), (31, 47, 3), (4, 5, 3), (1, 9, 3), (1, 1)])
@pytest.mark.parametrize("border,mode", [("symmetric", "author"), ("reflect101", "opencv")])
def test_reconstruction(shape, border, mode):
    image = np.random.default_rng(7).random(shape, dtype=np.float32)
    original = image.copy()
    pyramid = laplacian_pyramid(image, border=border, expansion=mode)
    result = reconstruct(pyramid, expansion=mode)
    assert result.dtype == np.float32
    assert np.max(np.abs(result - image)) < 1e-5
    np.testing.assert_array_equal(image, original)


@pytest.mark.parametrize("shape", [(13, 18), (14, 17, 3), (2, 2, 3), (1, 1), (1, 7)])
@pytest.mark.parametrize(
    "border,cvborder",
    [
        ("reflect101", cv2.BORDER_REFLECT_101),
        ("symmetric", cv2.BORDER_REFLECT),
        ("replicate", cv2.BORDER_REPLICATE),
    ],
)
def test_reduce_matches_opencv_kernel_and_border(shape, border, cvborder):
    image = np.random.default_rng(10).random(shape)
    expected = cv2.pyrDown(image, borderType=cvborder)
    np.testing.assert_allclose(reduce(image, border=border), expected, atol=1e-14, rtol=0)


@pytest.mark.parametrize("shape", [(6, 9), (7, 8, 3), (2, 2, 3), (1, 1), (1, 5, 3)])
@pytest.mark.parametrize("odd", [(0, 0), (1, 0), (0, 1), (1, 1)])
def test_expand_matches_opencv_kernel_and_border(shape, odd):
    image = np.random.default_rng(11).random(shape)
    target = (2 * shape[0] - odd[0], 2 * shape[1] - odd[1])
    expected = cv2.pyrUp(image, dstsize=(target[1], target[0]))
    np.testing.assert_allclose(expand(image, target, mode="opencv"), expected, atol=1e-14, rtol=0)


def test_author_expansion_has_replicated_coarse_border():
    impulse = np.array([[1.0, 0.0], [0.0, 0.0]])
    response = np.array([7 / 8, 1 / 2, 1 / 8, 0])
    expected = np.outer(response, response)
    np.testing.assert_allclose(expand(impulse, (4, 4)), expected, rtol=0, atol=1e-15)
    assert expand(impulse, (4, 4), mode="opencv")[0, 0] == 9 / 16


@pytest.mark.parametrize("border,mode", [("symmetric", "author"), ("reflect101", "opencv")])
def test_constants_are_preserved_at_all_levels(border, mode):
    pyramid = gaussian_pyramid(np.full((23, 27, 3), 0.37), border=border)
    for fine, coarse in zip(pyramid[:-1], pyramid[1:], strict=True):
        np.testing.assert_allclose(fine, 0.37, atol=1e-15)
        np.testing.assert_allclose(expand(coarse, fine.shape, mode=mode), 0.37, atol=1e-15)


def test_depth_counts_total_levels():
    assert default_levels((32, 63)) == 5
    assert default_levels((32, 63), rule="opencv") == 6
    assert default_levels((1, 8)) == 1
    assert len(gaussian_pyramid(np.ones((17, 19)), levels=3)) == 3
    with pytest.raises(ValueError):
        gaussian_pyramid(np.ones((8, 8)), levels=0)
    with pytest.raises(ValueError):
        expand(np.ones((3, 3)), (7, 6))
