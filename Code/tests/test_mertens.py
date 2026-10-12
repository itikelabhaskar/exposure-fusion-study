"""Cue formulas, invariants and contract checks without dataset dependencies."""

import cv2
import numpy as np
import pytest

from mef.fusion.mertens import blend, fuse, normalized_weights, quality_maps
from mef.fusion.pyramid import default_levels
from mef.fusion.reference import merge_mertens


def stack():
    return np.random.default_rng(3).random((3, 17, 19, 3), dtype=np.float32)


def test_cues_on_known_colours_and_impulse():
    image = np.zeros((1, 5, 5, 3), np.float32)
    image[0, 2, 2] = 1
    maps = quality_maps(image)
    assert maps["contrast"][0, 2, 2] == pytest.approx(4)
    assert maps["contrast"][0, 2, 1] == pytest.approx(1)
    assert maps["contrast"][0, 1, 1] == 0
    image[:] = [1, 0, 0]
    maps = quality_maps(image)
    np.testing.assert_allclose(maps["saturation"], np.sqrt(2 / 9), rtol=1e-7)
    image[:] = 0.5
    np.testing.assert_array_equal(quality_maps(image)["exposedness"], 1)
    image[:] = 0
    np.testing.assert_allclose(quality_maps(image)["exposedness"], np.exp(-9.375), rtol=1e-7)


@pytest.mark.parametrize(
    "image", [stack(), np.zeros((4, 8, 9, 3), np.float32), np.ones((2, 8, 9, 3), np.float32)]
)
def test_weights_are_finite_nonnegative_and_normalised(image):
    weights = normalized_weights(image)
    assert weights.dtype == np.float32
    assert np.isfinite(weights).all() and np.all(weights >= 0)
    np.testing.assert_allclose(weights.sum(axis=0), 1, rtol=0, atol=1e-6)


def test_flat_zero_cues_have_uniform_epsilon_fallback():
    images = np.zeros((3, 7, 9, 3), np.float32)
    images[1] = 0.5
    images[2] = 1
    np.testing.assert_allclose(normalized_weights(images), 1 / 3, rtol=0, atol=2e-8)


@pytest.mark.parametrize("count", [1, 2, 5])
@pytest.mark.parametrize("border,expansion", [("symmetric", "author"), ("reflect101", "opencv")])
def test_identical_stack_returns_original(count, border, expansion):
    image = stack()[0]
    images = np.repeat(image[None], count, axis=0)
    result = fuse(images, pyramid_border=border, expansion=expansion)
    np.testing.assert_allclose(result, image, rtol=0, atol=1e-6)
    assert result.dtype == np.float32
    assert np.min(result) >= 0 and np.max(result) <= 1


@pytest.mark.parametrize(
    "disabled,change",
    [
        ({"contrast_weight": 0}, {"grayscale_weights": (1, 0, 0)}),
        ({"saturation_weight": 0}, {"saturation_scale": 5}),
        ({"exposure_weight": 0}, {"sigma": 0.4}),
    ],
)
def test_zero_exponent_disables_its_cue(disabled, change):
    images = stack()
    np.testing.assert_array_equal(
        normalized_weights(images, **disabled), normalized_weights(images, **disabled, **change)
    )


def test_all_disabled_means_uniform_and_one_level_is_pixel_blending():
    images = stack()
    weights = normalized_weights(images, contrast_weight=0, saturation_weight=0, exposure_weight=0)
    np.testing.assert_allclose(weights, 1 / 3, rtol=0, atol=2e-8)
    expected = np.sum(images.astype(np.float64) * weights[..., None], axis=0)
    np.testing.assert_allclose(blend(images, weights, levels=1), expected, atol=1e-7, rtol=0)


def test_purity_permutation_and_clipping():
    images = stack()
    original = images.copy()
    images.flags.writeable = False
    raw = fuse(images, clip=False)
    np.testing.assert_allclose(fuse(images), np.clip(raw, 0, 1), rtol=0, atol=1e-7)
    np.testing.assert_allclose(fuse(images[::-1], clip=False), raw, rtol=0, atol=1e-6)
    np.testing.assert_array_equal(images, original)


def test_core_does_not_call_opencv_pyramids(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("library pyramids are forbidden in the implementation")

    monkeypatch.setattr(cv2, "pyrDown", forbidden)
    monkeypatch.setattr(cv2, "pyrUp", forbidden)
    fuse(stack())


def test_opencv_profile_agrees_on_synthetic_stack():
    images = stack()
    expected = merge_mertens(images, clip=False)
    actual = fuse(
        images,
        levels=default_levels(images.shape[1:3], rule="opencv"),
        grayscale_weights=(0.299, 0.587, 0.114),
        contrast_border="reflect101",
        saturation_scale=np.sqrt(3),
        pyramid_border="reflect101",
        expansion="opencv",
        clip=False,
    )
    np.testing.assert_allclose(actual, expected, rtol=0, atol=3e-6)
    assert expected.dtype == np.float32


@pytest.mark.parametrize(
    "kwargs",
    [
        {"contrast_weight": -1},
        {"exposure_weight": float("nan")},
        {"sigma": 0},
        {"epsilon": 0},
        {"contrast_border": "invalid"},
        {"grayscale_weights": (1, 1, 1)},
        {"levels": 0},
    ],
)
def test_invalid_parameters_are_rejected(kwargs):
    with pytest.raises(ValueError):
        fuse(stack(), **kwargs)


def test_invalid_array_contract_is_rejected():
    with pytest.raises(TypeError):
        fuse(stack().astype(np.float64))
    with pytest.raises(ValueError):
        fuse(stack()[..., 0])
    invalid = stack()
    invalid[0, 0, 0, 0] = np.nan
    with pytest.raises(ValueError):
        fuse(invalid)
    with pytest.raises(ValueError):
        blend(stack(), np.ones((3, 17, 19), np.float32))
