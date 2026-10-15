"""Synthetic patch algebra, thresholds, histogram mapping and fusion invariants."""

import numpy as np
import pytest

from mef.fusion import spd_mef


def test_decomposition_reconstructs_coloured_and_zero_strength_patches():
    for patch in [np.arange(75).reshape(5, 5, 3) / 75, np.full((5, 5, 3), 0.25)]:
        strength, structure, mean = spd_mef.decompose(patch)
        np.testing.assert_allclose(strength * structure + mean, patch, rtol=0, atol=1e-15)
        if strength == 0:
            np.testing.assert_array_equal(structure, 0)


def test_histogram_matching_uses_bin_centres_and_half_bin_cdf_tolerance():
    source = np.array([[0.0, 0.5, 1.0]])
    target = np.array([[0.0, 0.0, 1.0]])
    np.testing.assert_array_equal(spd_mef.histogram_match(source, target), [[0, 0, 1]])
    np.testing.assert_allclose(
        spd_mef.histogram_match(source, np.full_like(target, 0.5)),
        np.full_like(source, 128 / 255),
        atol=0,
        rtol=0,
    )


def test_threshold_equalities_follow_code_instead_of_paper():
    ratio = np.array([0.799, 0.8, 0.801])
    np.testing.assert_array_equal(
        spd_mef.structure_acceptance(ratio, 0.5, 0.8, 0.01), [False, False, True]
    )
    assert spd_mef.intensity_acceptance(np.array([0.25]), np.array([0.125]), 0.125)[0]
    assert spd_mef.structure_acceptance(np.array([0.0]), 0.0, 0.8, 0.01)[0]


def test_default_disk_footprint_matches_native_geometry():
    footprint = spd_mef.disk_footprint(21)
    assert footprint.shape == (41, 41)
    assert footprint[0].sum() == 21
    assert footprint[10].sum() == 41
    np.testing.assert_array_equal(footprint, footprint[::-1, ::-1])


def test_identical_stack_has_no_rejections_and_variants_agree():
    image = np.random.default_rng(7).uniform(0.1, 0.9, (27, 31, 3)).astype(np.float32)
    stack = np.repeat(image[None], 3, axis=0)
    baseline = spd_mef.fuse(stack, variant="baseline", patch_size=5)
    robust, info = spd_mef.fuse(stack, variant="robust", patch_size=5, return_intermediates=True)
    assert np.all(info["consistency"][:3] == 1)
    np.testing.assert_allclose(robust, baseline, rtol=0, atol=2e-6)
    # Author's +.001 strength offset intentionally perturbs exact identity.
    np.testing.assert_allclose(robust[5:-5, 5:-5], image[5:-5, 5:-5], rtol=0, atol=0.001)
    ideal = spd_mef.fuse(
        stack, variant="baseline", patch_size=5, strength_epsilon=0, structure_epsilon=0
    )
    np.testing.assert_allclose(ideal, image, rtol=0, atol=1e-5)


def test_flat_stack_is_finite_and_inputs_are_unchanged():
    stack = np.full((3, 25, 29, 3), 0.5, np.float32)
    before = stack.copy()
    result = spd_mef.fuse(stack)
    assert result.dtype == np.float32
    assert np.isfinite(result).all()
    np.testing.assert_allclose(result, 0.5, rtol=0, atol=1e-6)
    np.testing.assert_array_equal(stack, before)


@pytest.mark.parametrize(
    "options",
    [{"patch_size": 4}, {"stride": 0}, {"p": -1}, {"sigma_global": 0}, {"variant": "other"}],
)
def test_invalid_parameters_are_rejected(options):
    with pytest.raises(ValueError):
        spd_mef.fuse(np.zeros((3, 25, 29, 3), np.float32), **options)
