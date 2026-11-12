"""Synthetic checks of the SPD-MEF paths the dataset validation alone covered
(fusion code audit, Project Report/analysis/code_audit_fusion.md: rejection and replacement,
reference selection, the disk at sizes other than 21)."""

import numpy as np
import pytest

from mef.fusion import spd_mef


def textured(h=96, w=96, seed=0):
    rng = np.random.default_rng(seed)
    base = rng.uniform(0.2, 0.8, (h // 8, w // 8, 3))
    return np.kron(base, np.ones((8, 8, 1)))


def stack_with_moving_square(levels=(0.35, 0.5, 0.65), flat=False):
    """Three exposures of a static texture (gains); an object appears only in the third.
    The object is textured (a different pattern) unless flat=True."""
    scene = textured()
    frames = [np.clip(scene * (g / 0.5), 0, 1) for g in levels]
    frames[2] = frames[2].copy()
    frames[2][30:62, 30:62] = 0.95 if flat else textured(32, 32, seed=7)
    return np.stack(frames).astype(np.float32)


def test_three_exposures_use_the_middle_one_as_reference():
    stack = stack_with_moving_square()
    assert spd_mef.select_reference(stack) == 1


def test_reference_with_fewest_clipped_patches_wins_for_two_and_four():
    dark = np.full((40, 40, 3), 0.002, np.float32)  # every patch under-exposed
    good = np.full((40, 40, 3), 0.5, np.float32)
    assert spd_mef.select_reference(np.stack([dark, good])) == 1
    bright = np.full((40, 40, 3), 0.999, np.float32)
    assert spd_mef.select_reference(np.stack([dark, good, good, bright])) == 1


def test_robust_rejects_the_moving_object_and_keeps_the_static_rest():
    stack = stack_with_moving_square()
    _, info = spd_mef.fuse(stack, variant="robust", patch_size=11, return_intermediates=True)
    kept = info["consistency"][2]  # patch grid of the third exposure
    r = 11 // 2
    inside = kept[30 - r + 3 : 62 - r - 3, 30 - r + 3 : 62 - r - 3]
    far = kept[: 20 - r, : 20 - r]
    assert inside.mean() < 0.1, "patches on the moving square must be rejected"
    assert far.mean() > 0.9, "static patches far from it must be kept"
    # the latent copy is used exactly where the original is rejected
    latent = info["consistency"][3 + 1]  # extended order: 0,1,2 originals; 3 = latent of 0; 4 = latent of 2
    assert np.allclose(latent, 1 - kept)


def test_robust_removes_the_ghost_that_the_baseline_keeps():
    stack = stack_with_moving_square()
    robust = spd_mef.fuse(stack, variant="robust", patch_size=11)
    baseline = spd_mef.fuse(stack, variant="baseline", patch_size=11)
    reference = stack[1]
    region = (slice(36, 56), slice(36, 56))
    err_robust = np.abs(robust[region].mean() - reference[region].mean())
    err_baseline = np.abs(baseline[region].mean() - reference[region].mean())
    assert err_robust < err_baseline, "robust must follow the reference where the object moved"


def test_a_flat_object_over_texture_partly_passes_the_structure_test():
    """Known blind spot, kept as a test: with zero variance the SSIM-style ratio
    (cov + C) / (sigma1 sigma2 + C) is C / C = 1, so patches lying wholly inside a flat
    moving object can be accepted as consistent. The brightness test catches only part."""
    stack = stack_with_moving_square(flat=True)
    _, info = spd_mef.fuse(stack, variant="robust", patch_size=11, return_intermediates=True)
    r = 11 // 2
    inside = info["consistency"][2][30 - r + 3 : 62 - r - 3, 30 - r + 3 : 62 - r - 3]
    assert 0.0 < inside.mean() < 0.5


@pytest.mark.parametrize(
    "radius, side, top", [(3, 5, 5), (5, 9, 5), (11, 21, 9), (15, 29, 13), (21, 41, 21), (31, 61, 29), (40, 79, 35)]
)
def test_disk_matches_matlab_octagon_at_three_sizes(radius, side, top):
    # MATLAB R2026b getnhood(strel('disk', r)), measured 2026-11-30: side length and
    # top-row width. The full arrays were also compared and are identical.
    footprint = spd_mef.disk_footprint(radius)
    assert footprint.shape == (side, side)
    assert int(footprint[0].sum()) == top
    assert np.array_equal(footprint, footprint[::-1]) and np.array_equal(footprint, footprint.T)
