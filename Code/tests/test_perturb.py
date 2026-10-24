"""Known geometric invariants; synthetic arrays only."""

import cv2
import numpy as np
import pytest

from mef.align import perturb


def test_zero_motion_is_exact_and_no_resampling_changes_pixels():
    image = np.random.default_rng(5).random((3, 37, 49, 3), dtype=np.float32)
    for kind in ("translation", "rotation"):
        matrices = perturb.transforms(image.shape, magnitude=0, kind=kind, seed=8, reference=1)
        np.testing.assert_array_equal(perturb.apply(image, matrices), image)


def test_seeded_transforms_preserve_reference_and_scale_direction():
    shape = (3, 63, 79, 3)
    a = perturb.transforms(shape, magnitude=1, kind="translation", seed=12, reference=1)
    b = perturb.transforms(shape, magnitude=2, kind="translation", seed=12, reference=1)
    np.testing.assert_array_equal(
        a, perturb.transforms(shape, magnitude=1, kind="translation", seed=12, reference=1)
    )
    np.testing.assert_allclose(a[1], np.eye(2, 3), atol=0)
    np.testing.assert_allclose(np.linalg.norm(a[[0, 2], :, 2], axis=1), 1)
    np.testing.assert_allclose(b[:, :, 2], 2 * a[:, :, 2])
    assert not np.array_equal(
        a, perturb.transforms(shape, magnitude=1, kind="translation", seed=13, reference=1)
    )


def test_rotation_keeps_image_centre_fixed_and_control_has_zero_relative_motion():
    shape = (3, 63, 79, 3)
    matrices = perturb.transforms(shape, magnitude=0.5, kind="rotation", seed=7, reference=1)
    centre = np.array([(79 - 1) / 2, (63 - 1) / 2, 1])
    np.testing.assert_allclose(matrices @ centre, np.tile(centre[:2], (3, 1)), atol=1e-12)
    control = perturb.transforms(
        shape, magnitude=2, kind="translation", seed=7, reference=1, control=True
    )
    np.testing.assert_array_equal(control, np.repeat(control[:1], 3, axis=0))


def test_subpixel_round_trip_retains_smooth_detail_away_from_borders():
    y, x = np.mgrid[:80, :96]
    gray = (0.5 + 0.15 * np.sin(x / 8) + 0.15 * np.cos(y / 9)).astype(np.float32)
    stack = np.repeat(np.repeat(gray[None, ..., None], 3, axis=-1), 2, axis=0)
    matrices = perturb.transforms(
        stack.shape, magnitude=0.5, kind="translation", seed=4, reference=1
    )
    warped = perturb.apply(stack, matrices)
    restored = perturb.apply(warped, np.stack([cv2.invertAffineTransform(m) for m in matrices]))
    assert np.max(np.abs(perturb.crop(restored, 8) - perturb.crop(stack, 8))) < 0.002


@pytest.mark.parametrize("margin", [-1, 40])
def test_invalid_crop_is_rejected(margin):
    with pytest.raises(ValueError):
        perturb.crop(np.zeros((80, 96, 3), np.float32), margin)
