"""Runtime isolation and numerical diagnostic tests using synthetic arrays only."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest
from scipy.io import savemat

SCRIPT = Path(__file__).resolve().parents[2] / "Evaluation" / "m2" / "compare_reference.py"
spec = importlib.util.spec_from_file_location("m2_comparison", SCRIPT)
comparison = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparison)


def reference_file(output, runtime, *, check=0.0, value=0.25):
    folder = output / ("reference_" + runtime.lower())
    folder.mkdir()
    shape = (8, 9, 3, 2)
    image = np.full(shape, value)
    cue = np.ones((8, 9, 2))
    savemat(
        folder / "reference.mat",
        {
            "runtime_name": runtime,
            "runtime_version": "test-version",
            "image_package_version": "test-image",
            "pin": comparison.PIN,
            "I": image,
            "C": cue,
            "S": cue,
            "E": cue,
            "W": cue / 2,
            "R": image[..., 0],
            "file_names": ["A.jpg", "B.jpg"],
            "coefficients": [0.298936, 0.587043, 0.114021],
            "export_check_max_abs": check,
        },
    )


def test_runtime_exports_coexist_and_legacy_is_ignored(tmp_path):
    reference_file(tmp_path, "Octave", value=0.2)
    reference_file(tmp_path, "MATLAB", value=0.7)
    (tmp_path / "reference").mkdir()
    (tmp_path / "reference" / "reference.mat").write_bytes(b"legacy must not be read")
    refs = comparison.load_references(tmp_path)
    assert set(refs) == {"octave", "matlab"}
    assert refs["octave"]["I"][0, 0, 0, 0] == 0.2
    assert refs["matlab"]["I"][0, 0, 0, 0] == 0.7
    assert refs["octave"]["runtime_version"] == "test-version"


@pytest.mark.parametrize("check", [np.nan, np.inf, 1e-6, -1.0])
def test_invalid_export_verification_is_rejected(tmp_path, check):
    reference_file(tmp_path, "Octave", check=check)
    with pytest.raises(ValueError, match="export"):
        comparison.load_references(tmp_path)


def test_runtime_folder_must_match_recorded_runtime(tmp_path):
    reference_file(tmp_path, "Octave")
    (tmp_path / "reference_octave").rename(tmp_path / "reference_matlab")
    with pytest.raises(ValueError, match="runtime"):
        comparison.load_references(tmp_path)


def test_double_weight_experiment_preserves_exact_input_and_precision():
    image = np.empty((2, 8, 9, 3), dtype=np.float64)
    image[:] = [0.2 + 3e-10, 0.4, 0.7]
    maps, weights = comparison.double_precision_weights(image, (0.298936, 0.587043, 0.114021))
    expected_saturation = np.std(image, axis=-1, dtype=np.float64)
    expected_exposedness = np.exp(-np.sum((image - 0.5) ** 2, axis=-1) / 0.08)
    assert weights.dtype == np.float64
    np.testing.assert_allclose(maps["saturation"], expected_saturation, rtol=0, atol=1e-15)
    np.testing.assert_allclose(maps["exposedness"], expected_exposedness, rtol=0, atol=1e-15)
    np.testing.assert_allclose(weights, 0.5, rtol=0, atol=1e-15)


def test_weight_spatial_evidence_counts_pixels_not_exposures():
    expected = np.full((2, 8, 8), 0.5)
    actual = expected.copy()
    actual[:, 3, 5] += [0.1, -0.1]
    actual[:, 1, 1] += [5e-7, -5e-7]
    contrast = np.full((2, 8, 8), 0.01)
    contrast[:, 3, 5] = 0
    evidence = comparison.weight_difference_evidence(actual, expected, contrast)
    assert evidence["pixels_above_1e_6"] == 1
    assert evidence["pixels_above_1e_3"] == 1
    assert evidence["near_zero_contrast_pixels"] == 1
    assert evidence["affected_near_zero_contrast_pixels"] == 1
    assert evidence["affected_bbox_yx_half_open"] == [3, 5, 4, 6]
    assert evidence["grid_4x4_counts"][1][2] == 1
    assert sum(map(sum, evidence["grid_4x4_counts"])) == 1


def test_decoder_statistics_use_signed_byte_errors_and_spatial_energy():
    reference = np.zeros((2, 8, 8, 3), np.uint8)
    python = reference.copy()
    python[0, 3, 5, 0] = 3
    python[1, 1, 1, 1] = 4
    reference[0, 3, 5, 2] = 8
    result = comparison.decoder_error_statistics(
        python, reference, {"one": {"x": 5, "y": 3, "width": 1, "height": 1}}
    )
    assert result["global"]["nonzero_values"] == 3
    assert result["global"]["max_abs_bytes"] == 8
    assert result["global"]["rmse_bytes"] == pytest.approx(np.sqrt(89 / 384))
    assert result["channels"]["B"]["mean_signed_bytes"] == pytest.approx(-8 / 128)
    assert result["spatial"]["nonzero_locations"] == 2
    assert result["fixed_crops"]["one"]["squared_error_share"] == pytest.approx(73 / 89)
    assert sum(
        c["squared_error_share"] for row in result["spatial"]["grid_4x4"] for c in row
    ) == pytest.approx(1)


def test_fusion_error_decomposition_keeps_the_cross_term():
    author = np.zeros((3, 4, 3))
    on_runtime = np.full_like(author, 0.1)
    on_python = np.full_like(author, 0.3)
    result = comparison.fusion_error_decomposition(on_python, on_runtime, author)
    assert result["mse_total"] == pytest.approx(0.09)
    assert result["mse_algorithm"] == pytest.approx(0.01)
    assert result["mse_decoder_propagated"] == pytest.approx(0.04)
    assert result["cross_term"] == pytest.approx(0.04)
    assert abs(result["mse_identity_residual"]) < 1e-15


def test_error_decomposition_handles_exact_cancellation():
    zero = np.zeros((3, 4, 3))
    result = comparison.fusion_error_decomposition(zero, zero + 0.1, zero)
    assert result["mse_total"] == 0
    assert result["cross_term"] == pytest.approx(-0.02)
    assert result["total_psnr_db"] == "inf"
    assert result["energy_fractions"] is None


@pytest.mark.parametrize("runtime,flag", [("matlab", "-batch"), ("octave", "--eval")])
def test_reference_command_uses_the_runtime_batch_protocol(runtime, flag):
    executable = Path("runtime.exe")
    command = comparison.reference_command(runtime, executable)
    assert command[0] == str(executable)
    assert flag in command
    assert command[-1] == "addpath('matlab'); m2_reference"
    assert ("--no-gui" in command) == (runtime == "octave")


def test_reference_command_rejects_unknown_runtime():
    with pytest.raises(ValueError, match="runtime"):
        comparison.reference_command("unknown", Path("runtime.exe"))


def test_native_runtime_pair_comparison_uses_corresponding_arrays(tmp_path):
    reference_file(tmp_path, "Octave", value=0.2)
    reference_file(tmp_path, "MATLAB", value=0.7)
    result = comparison.cross_runtime_agreement(comparison.load_references(tmp_path))
    assert result["decoded_rgb"]["max_abs"] == pytest.approx(0.5)
    assert result["fused"]["psnr_db"] == pytest.approx(-20 * np.log10(0.5))
    assert result["weights"]["max_abs"] == 0
    assert result["contrast"]["psnr_db"] == "inf"


def test_native_runtime_pair_needs_both_exports():
    assert comparison.cross_runtime_agreement({}) == {}


def test_native_runtime_pair_rejects_exposure_order_mismatch(tmp_path):
    reference_file(tmp_path, "Octave")
    reference_file(tmp_path, "MATLAB")
    refs = comparison.load_references(tmp_path)
    refs["matlab"]["file_names"] = ["B.jpg", "A.jpg"]
    with pytest.raises(ValueError, match="order"):
        comparison.cross_runtime_agreement(refs)
