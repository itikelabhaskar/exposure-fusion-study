"""Data layer: I/O conventions, manifests, checksums, resize policy, crops. No datasets."""

import cv2
import numpy as np
import pytest

from mef.data.crops import select_crops
from mef.data.io import read_image, sha256_file, write_image
from mef.data.loader import ChecksumError, load_stack
from mef.data.manifest import FileEntry, Manifest, Scene, load_manifest, save_manifest
from mef.data.resize import apply_policy, target_size


def make_scene(tmp_path, levels=(0.2, 0.5, 0.8), shape=(6, 8)):
    entries = []
    for i, level in enumerate(levels):
        image = np.full((*shape, 3), level, np.float32)
        image[0, 0] = (1.0, 0.0, 0.0)  # a red pixel pins the channel order
        path = tmp_path / f"e{i}.png"
        write_image(path, image)
        entries.append(FileEntry(path.name, sha256_file(path)))
    return Scene("s", shape[1], shape[0], tuple(entries))


def test_round_trip_and_rgb_order(tmp_path):
    scene = make_scene(tmp_path)
    stack = load_stack(scene, root=tmp_path)
    assert stack.shape == (3, 6, 8, 3) and stack.dtype == np.float32
    assert stack[:, 0, 0].tolist() == [[1.0, 0.0, 0.0]] * 3
    assert np.allclose(stack[:, 1, 1, 0], [0.2, 0.5, 0.8], atol=1 / 255)


def test_bgr_file_is_read_as_rgb(tmp_path):
    bgr = np.zeros((2, 2, 3), np.uint8)
    bgr[..., 0] = 255  # blue in OpenCV's order
    cv2.imwrite(str(tmp_path / "b.png"), bgr)
    assert read_image(tmp_path / "b.png")[0, 0].tolist() == [0.0, 0.0, 1.0]


def test_sixteen_bit_gray_and_unicode_path(tmp_path):
    gray = np.full((3, 3), 65535, np.uint16)
    path = tmp_path / "副本.png"
    ok, buf = cv2.imencode(".png", gray)
    assert ok
    buf.tofile(str(path))
    image = read_image(path)
    assert image.shape == (3, 3, 3) and np.all(image == 1.0)


def test_checksum_mismatch_raises(tmp_path):
    scene = make_scene(tmp_path)
    write_image(tmp_path / "e1.png", np.zeros((6, 8, 3), np.float32))
    with pytest.raises(ChecksumError):
        load_stack(scene, root=tmp_path)
    assert load_stack(scene, root=tmp_path, verify=False).shape == (3, 6, 8, 3)


def test_shape_mismatch_raises(tmp_path):
    scene = make_scene(tmp_path)
    wrong = Scene("s", 9, 6, scene.exposures)
    with pytest.raises(ValueError, match="shape"):
        load_stack(wrong, root=tmp_path)


def test_manifest_round_trip_and_validation(tmp_path):
    scene = make_scene(tmp_path)
    entry = FileEntry("x.png", "0" * 64, {"label": "A", "mean_luma": 0.3})
    scene = Scene(scene.id, scene.width, scene.height, (entry,), {"crops": {}})
    manifest = Manifest("T", {"url": "u"}, (scene,), ("n",))
    save_manifest(manifest, tmp_path / "t.json")
    again = load_manifest(tmp_path / "t.json")
    assert again == manifest and again.scene("s").exposures[0].meta["label"] == "A"
    raw = manifest.to_json()
    raw["scenes"] = raw["scenes"] * 2
    with pytest.raises(ValueError, match="duplicate"):
        Manifest.from_json(raw)
    raw["schema"] = 99
    with pytest.raises(ValueError, match="schema"):
        Manifest.from_json(raw)


def test_resize_policy():
    assert target_size(1000, 2000, None) == (1000, 2000)
    assert target_size(1000, 2000, 4000) == (1000, 2000)  # never upscale
    assert target_size(1000, 2000, 1000) == (500, 1000)
    stack = np.random.default_rng(0).random((2, 40, 80, 3), dtype=np.float32)
    small = apply_policy(stack, 20)
    assert small.shape == (2, 10, 20, 3) and small.dtype == np.float32
    assert apply_policy(stack[0], 20).shape == (10, 20, 3)
    assert apply_policy(stack, None) is stack


def test_crops_find_planted_regions():
    stack = np.full((3, 64, 96, 3), 0.5, np.float32)
    checker = (np.indices((16, 16)).sum(0)[..., None] % 2).astype(np.float32)
    stack[2, :, :48] = 1.0  # a large blown-out area in the brightest exposure ...
    stack[0, 40:56, 20:36] = 0.3 + 0.4 * checker  # ... with detail in the darkest here
    stack[0, 4:20, 70:86] = 0.0  # shadow in the darkest ...
    stack[2, 4:20, 70:86] = 0.2 + 0.6 * checker  # ... with detail in the brightest
    stack[1, 30:46, 60:76] = checker  # texture in the middle exposure
    crops = select_crops(stack, size=16)
    # The 16 px window moves on a 4 px grid, so it lands within 4 px of each planted patch.
    planted = {"highlights": (40, 20), "shadows": (4, 70), "texture": (30, 60)}
    for kind, (y, x) in planted.items():
        assert abs(crops[kind]["y"] - y) <= 4 and abs(crops[kind]["x"] - x) <= 4, kind
        assert crops[kind]["size"] == 16 and crops[kind]["informative"]
    flat = select_crops(np.full((3, 32, 32, 3), 0.5, np.float32), size=16)
    assert not any(c["informative"] for c in flat.values())


def test_load_stack_streams_subset_and_resize(tmp_path):
    """Selected exposures come back resized one at a time, in the requested order."""
    scene = make_scene(tmp_path)
    full = load_stack(scene, root=tmp_path)
    part = load_stack(scene, root=tmp_path, indices=[2, 0], max_side=4)
    assert part.shape == (2, 3, 4, 3) and part.dtype == np.float32
    np.testing.assert_allclose(part[1], apply_policy(full[0], 4))
    with pytest.raises(ValueError):
        load_stack(scene, root=tmp_path, indices=[3])


def test_edge_and_motion_crops_find_planted_features():
    """The edge crop sits on a bright/dark boundary; the motion crop on a moved block."""
    from mef.data.crops import select_edge_crop, select_motion_crop

    stack = np.full((3, 256, 256, 3), 0.2, np.float32)
    stack[:, :, 150:] = 0.8  # one vertical boundary at x = 150
    for i, gain in enumerate((0.5, 1.0, 1.5)):
        stack[i] = np.clip(stack[i] * gain, 0, 1)
    edge = select_edge_crop(stack, size=64)
    assert edge["informative"] and edge["x"] <= 150 <= edge["x"] + 64
    stack[2, 20:60, 20:60] = 0.3  # an object present only in the brightest exposure
    motion = select_motion_crop(stack, reference=1, size=64)
    assert motion["informative"] and motion["x"] <= 40 <= motion["x"] + 64
    assert motion["y"] <= 40 <= motion["y"] + 64


def test_resize_policy_stays_within_unit_range():
    """Area resampling must not push values past [0, 1] by float rounding."""
    image = np.ones((1000, 1500, 3), np.float32)  # unclipped, this resize gives 1 + 1.2e-7
    out = apply_policy(image, 683)
    assert out.min() >= 0.0 and out.max() <= 1.0
