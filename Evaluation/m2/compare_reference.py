"""Compare raw arrays; run: uv run python Evaluation/m2/compare_reference.py.

All I/O is confined to this reproduction script, not the package's data stage.
JPEGs load with OpenCV BGR -> RGB exactly once here, then float32 /255.
Crop coordinates are frozen from inputs before any fusion output is computed.
"""

import argparse
import csv
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import cv2
import numpy as np
from scipy.io import loadmat
from scipy.ndimage import gaussian_filter

from mef.fusion.mertens import (
    _quality_maps,
    blend,
    blend_pyramids,
    fuse,
    normalized_weights,
    quality_maps,
)
from mef.fusion.pyramid import default_levels, laplacian_pyramid
from mef.fusion.reference import merge_mertens

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "results" / "m2"
PIN = "03e24695607550dce146ed58e2354a12c843eb99"
REFERENCE = ROOT / "external" / "exposure-fusion"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


def load_sample() -> tuple[np.ndarray, list[dict]]:
    """Use only the pinned author's sample; exposure order is input-mean ascending."""
    if git("-C", str(REFERENCE), "rev-parse", "HEAD") != PIN:
        raise RuntimeError("fetch the pinned author reference first")
    paths = sorted((REFERENCE / "house").glob("*.jpg"))
    if len(paths) != 4:
        raise RuntimeError("expected exactly four pinned sample images")
    images, records = [], []
    for path in paths:
        if git("-C", str(REFERENCE), "status", "--porcelain", "--", "house/" + path.name):
            raise RuntimeError("sample file differs from the pinned checkout")
        bgr = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if bgr is None:
            raise RuntimeError("sample image cannot be decoded")
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)  # Reproduction-only I/O boundary.
        image = rgb.astype(np.float32) / np.float32(255)
        images.append(image)
        records.append(
            {
                "file": path.name,
                "sha256": sha256(path),
                "shape": list(image.shape),
                "mean_rgb": float(np.mean(image, dtype=np.float64)),
            }
        )
    order = np.argsort([record["mean_rgb"] for record in records], kind="stable")
    return np.stack([images[i] for i in order]), [records[i] for i in order]


def sample_manifest(stack: np.ndarray, records: list[dict]) -> dict:
    """Deterministic input-only 64px crops; no fused result is inspected."""
    gray = np.mean(stack[len(stack) // 2].astype(np.float64), axis=-1)
    size = min(64, *gray.shape)
    smooth = gaussian_filter(gray, sigma=2, mode="reflect")
    dy, dx = np.gradient(smooth)
    edges = np.hypot(dx, dy)
    candidates = []
    for y in range(0, gray.shape[0] - size + 1, max(1, size // 2)):
        for x in range(0, gray.shape[1] - size + 1, max(1, size // 2)):
            patch = gray[y : y + size, x : x + size]
            candidates.append(
                {
                    "x": x,
                    "y": y,
                    "width": size,
                    "height": size,
                    "mean": float(patch.mean()),
                    "variance": float(patch.var()),
                    "edge": float(edges[y : y + size, x : x + size].mean()),
                }
            )
    crops = {}
    for name, field, descending in [
        ("highlight", "mean", True),
        ("shadow", "mean", False),
        ("texture", "variance", True),
        ("static_boundary", "edge", True),
    ]:
        ordered = sorted(candidates, key=lambda c: c[field], reverse=descending)
        eligible = [
            c
            for c in ordered
            if (name != "shadow" or c["mean"] >= 0.03)
            and (c["x"], c["y"]) not in {(v["x"], v["y"]) for v in crops.values()}
        ]
        choice = (eligible or ordered)[0]
        crops[name] = {k: choice[k] for k in ("x", "y", "width", "height")}
    manifest = {
        "scene": "author-house",
        "scene_count": 1,
        "reference_commit": PIN,
        "decoder": "OpenCV IMREAD_COLOR; BGR to RGB; float32 /255",
        "input_files_darkest_to_brightest": records,
        "crop_policy": (
            "64px grid stride32 on upper-middle input: max mean, min mean>=0.03, "
            "max variance, max sigma2 gradient; distinct origins; ties row-major"
        ),
        "crops_fixed_before_fusion": crops,
        "registration": "raw sample; no registration or synthetic perturbation",
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    path = OUTPUT / "sample_manifest.json"
    if path.exists() and json.loads(path.read_text()) != manifest:
        raise RuntimeError(
            "frozen input/crop manifest changed; investigate instead of silently replacing"
        )
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def provenance(manifest: dict) -> dict:
    cpu = platform.processor()
    if os.name == "nt":
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        ) as key:
            cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    sources = sorted((ROOT / "Code" / "mef" / "fusion").glob("*.py"))
    sources += sorted((ROOT / "Evaluation" / "m2").glob("*.py"))
    sources.append(ROOT / "matlab" / "m2_reference.m")
    return {
        "created_utc": datetime.now(UTC).isoformat(),
        "git_commit": git("rev-parse", "HEAD"),
        "worktree_dirty": bool(git("status", "--porcelain")),
        "source_sha256": {p.relative_to(ROOT).as_posix(): sha256(p) for p in sources},
        "packages": {
            p: importlib.metadata.version(p)
            for p in (
                "numpy",
                "opencv-python-headless",
                "scipy",
                "scikit-image",
                "matplotlib",
                "pandas",
            )
        },
        "python": platform.python_version(),
        "os": platform.platform(),
        "cpu": cpu,
        "logical_cpus": os.cpu_count(),
        "opencv_threads": cv2.getNumThreads(),
        "seed": None,
        "stochastic_operations": "none",
        "manifest": manifest,
    }


def stats(actual: np.ndarray, expected: np.ndarray) -> dict:
    """PSNR is array agreement with a concrete reference, not MEF quality."""
    if (
        actual.shape != expected.shape
        or not np.isfinite(actual).all()
        or not np.isfinite(expected).all()
    ):
        raise ValueError("comparison arrays must have equal shape and finite values")
    delta = actual.astype(np.float64) - expected.astype(np.float64)
    rmse = float(np.sqrt(np.mean(delta**2, dtype=np.float64)))
    return {
        "max_abs": float(np.max(np.abs(delta))),
        "rmse": rmse,
        "psnr_db": "inf" if rmse == 0 else float(-20 * np.log10(rmse)),
        "data_range": 1.0,
        "elements": int(delta.size),
    }


def double_precision_weights(stack: np.ndarray, coefficients: tuple) -> tuple[dict, np.ndarray]:
    """Run the core's double cue calculations on unrounded input, for diagnosis only.

    Public package inputs/weights stay float32. This is an explicit experimental
    work-array path; promoting an already rounded input cannot undo quantisation.
    """
    if stack.dtype != np.float64 or not np.isfinite(stack).all():
        raise ValueError("precision experiment requires finite float64 work arrays")
    maps = _quality_maps(
        stack,
        sigma=0.2,
        grayscale_weights=coefficients,
        contrast_border="replicate",
        saturation_scale=1.0,
    )
    product = maps["contrast"] * maps["saturation"] * maps["exposedness"] + 1e-12
    return maps, product / np.sum(product, axis=0, dtype=np.float64)


def weight_difference_evidence(
    actual: np.ndarray, expected: np.ndarray, contrast_reference: np.ndarray
) -> dict:
    delta = np.max(np.abs(actual.astype(np.float64) - expected), axis=0)
    affected = delta > 1e-6
    near_zero = np.max(contrast_reference, axis=0) <= 1e-6
    coordinates = np.argwhere(affected)
    bbox = (
        None
        if not coordinates.size
        else [
            int(coordinates[:, 0].min()),
            int(coordinates[:, 1].min()),
            int(coordinates[:, 0].max()) + 1,
            int(coordinates[:, 1].max()) + 1,
        ]
    )
    grid = [
        [int(cell.sum()) for cell in np.array_split(rows, 4, axis=1)]
        for rows in np.array_split(affected, 4, axis=0)
    ]
    selected = contrast_reference[:, affected]
    return {
        "threshold_absolute_weight": 1e-6,
        "threshold_max_contrast": 1e-6,
        "pixels_total": int(delta.size),
        "pixels_above_1e_6": int(affected.sum()),
        "pixels_above_1e_3": int(np.sum(delta > 1e-3)),
        "near_zero_contrast_pixels": int(near_zero.sum()),
        "affected_near_zero_contrast_pixels": int(np.sum(affected & near_zero)),
        "affected_bbox_yx_half_open": bbox,
        "grid_4x4_counts": grid,
        "reference_contrast_percentiles_at_affected_pixels": (
            dict(
                zip(
                    ["min", "p50", "p90", "p99", "max"],
                    np.percentile(selected, [0, 50, 90, 99, 100]).tolist(),
                    strict=True,
                )
            )
            if selected.size
            else None
        ),
    }


def _blend_work_arrays(stack: np.ndarray, weights: np.ndarray) -> np.ndarray:
    pyramids = [laplacian_pyramid(image.astype(np.float64)) for image in stack]
    return blend_pyramids(pyramids, weights, clip=False)


def author_precision_experiment(ref: dict, baseline_fused: np.ndarray) -> dict:
    exact = np.transpose(ref["I"], (3, 0, 1, 2)).astype(np.float64)
    rounded = exact.astype(np.float32)
    coefficients = tuple(float(n) for n in np.ravel(ref["coefficients"]))
    expected_weights = np.transpose(ref["W"], (2, 0, 1))
    expected_contrast = np.transpose(ref["C"], (2, 0, 1))
    baseline_weights = normalized_weights(rounded, grayscale_weights=coefficients)
    rounded_maps, promoted_weights = double_precision_weights(
        rounded.astype(np.float64), coefficients
    )
    exact_maps, exact_weights = double_precision_weights(exact, coefficients)
    promoted_fused = _blend_work_arrays(rounded, promoted_weights)
    exact_fused = _blend_work_arrays(exact, exact_weights)
    exact_weights_rounded_images = _blend_work_arrays(rounded, exact_weights)
    evidence = weight_difference_evidence(baseline_weights, expected_weights, expected_contrast)
    delta = np.max(np.abs(baseline_weights.astype(np.float64) - expected_weights), axis=0)
    affected = delta > 1e-6
    reference_products = (
        np.transpose(ref["C"], (2, 0, 1))
        * np.transpose(ref["S"], (2, 0, 1))
        * np.transpose(ref["E"], (2, 0, 1))
    )
    product_sum = reference_products.sum(axis=0, dtype=np.float64)
    guard_sum = exact.shape[0] * 1e-12
    bands = [
        0,
        guard_sum,
        10 * guard_sum,
        100 * guard_sum,
        1000 * guard_sum,
        10000 * guard_sum,
        float("inf"),
    ]
    denominator_bands = []
    for lower, upper in zip(bands[:-1], bands[1:], strict=True):
        mask = (product_sum >= lower) & (product_sum < upper)
        denominator_bands.append(
            {
                "product_sum_lower": lower,
                "product_sum_upper": "inf" if np.isinf(upper) else upper,
                "pixels": int(mask.sum()),
                "affected_pixels": int(np.sum(mask & affected)),
            }
        )
    evidence["affected_with_any_reference_contrast_le_1e_6"] = int(
        np.sum(affected & np.any(expected_contrast <= 1e-6, axis=0))
    )
    evidence["product_sum_bands_relative_to_total_epsilon"] = denominator_bands
    largest = []
    for flat in np.argsort(delta, axis=None, kind="stable")[-8:][::-1]:
        y, x = np.unravel_index(flat, delta.shape)
        largest.append(
            {
                "y": int(y),
                "x": int(x),
                "max_abs_weight_difference": float(delta[y, x]),
                "reference_contrast": expected_contrast[:, y, x].tolist(),
                "rounded_input_contrast": rounded_maps["contrast"][:, y, x].tolist(),
                "exact_input_contrast": exact_maps["contrast"][:, y, x].tolist(),
                "reference_weights": expected_weights[:, y, x].tolist(),
                "default_weights": baseline_weights[:, y, x].tolist(),
                "exact_double_weights": exact_weights[:, y, x].tolist(),
            }
        )
    variants = {}
    for label, weights, fused in [
        ("public_float32_input_and_output_weights", baseline_weights, baseline_fused),
        ("rounded_input_promoted_to_double_double_weights", promoted_weights, promoted_fused),
        ("exact_runtime_double_input_double_weights", exact_weights, exact_fused),
        ("rounded_images_exact_double_weights", exact_weights, exact_weights_rounded_images),
    ]:
        variants[label] = {
            "weights": stats(weights, expected_weights),
            "fused": stats(fused, ref["R"]),
        }
    return {
        "variants": variants,
        "weight_spatial_evidence": evidence,
        "largest_weight_disagreements": largest,
        "exact_double_cue_agreement": {
            key: stats(exact_maps[key], np.transpose(ref[ref_key], (2, 0, 1)))
            for key, ref_key in [("contrast", "C"), ("saturation", "S"), ("exposedness", "E")]
        },
        "input_quantisation": stats(rounded, exact),
        "maximum_distance_from_integer_decoded_bytes": float(
            np.max(np.abs(exact * 255 - np.rint(exact * 255)))
        ),
        "decision": (
            "Keep the public float32 boundary and existing float64 accumulation; "
            "exact double input is a reproduction-only diagnostic."
        ),
    }


def _byte_statistics(difference: np.ndarray) -> dict:
    work = difference.astype(np.float64)
    absolute = np.abs(work)
    rmse = float(np.sqrt(np.mean(work**2)))
    return {
        "values": int(work.size),
        "nonzero_values": int(np.count_nonzero(work)),
        "mean_signed_bytes": float(np.mean(work)),
        "mae_bytes": float(np.mean(absolute)),
        "rmse_bytes": rmse,
        "max_abs_bytes": int(absolute.max()),
        "psnr_db": "inf" if rmse == 0 else float(-20 * np.log10(rmse / 255)),
        "abs_byte_percentiles": dict(
            zip(
                ["p50", "p90", "p99", "p99_9", "max"],
                np.percentile(absolute, [50, 90, 99, 99.9, 100]).tolist(),
                strict=True,
            )
        ),
    }


def decoder_error_statistics(
    python_bytes: np.ndarray, runtime_bytes: np.ndarray, crops: dict
) -> dict:
    """Compare signed decoded byte differences before any fusion or /255 rounding."""
    if (
        python_bytes.dtype != np.uint8
        or runtime_bytes.dtype != np.uint8
        or python_bytes.shape != runtime_bytes.shape
        or python_bytes.ndim != 4
        or python_bytes.shape[-1] != 3
    ):
        raise ValueError("decoder comparison requires equally shaped uint8 RGB stacks")
    difference = python_bytes.astype(np.int16) - runtime_bytes.astype(np.int16)
    height, width = difference.shape[1:3]
    energy = np.mean(difference.astype(np.float64) ** 2, axis=(0, 3))
    total_energy = float(energy.sum())

    def region(mask):
        count = int(mask.sum())
        description = _byte_statistics(difference[:, mask, :]) if count else {}
        return {
            **description,
            "spatial_pixels": count,
            "squared_error_share": float(energy[mask].sum() / total_energy)
            if total_energy
            else 0.0,
        }

    grid = []
    for ys in np.array_split(np.arange(height), 4):
        row = []
        for xs in np.array_split(np.arange(width), 4):
            mask = np.zeros((height, width), bool)
            mask[np.ix_(ys, xs)] = True
            row.append(region(mask))
        grid.append(row)
    border_width = min(8, max(1, min(height, width) // 8))
    border = np.ones((height, width), bool)
    border[border_width : height - border_width, border_width : width - border_width] = False
    gray = np.mean(python_bytes[len(python_bytes) // 2].astype(np.float64) / 255, axis=-1)
    dy, dx = np.gradient(gaussian_filter(gray, sigma=2, mode="reflect"))
    gradient = np.hypot(dx, dy)
    threshold = float(np.quantile(gradient, 0.8))
    high_gradient = gradient >= threshold
    crop_results = {}
    for name, crop in crops.items():
        mask = np.zeros((height, width), bool)
        y, x, h, w = (crop[key] for key in ("y", "x", "height", "width"))
        mask[y : y + h, x : x + w] = True
        crop_results[name] = region(mask)
    return {
        "sign": "Python minus runtime decoded bytes; range 0..255; no floating input rounding",
        "global": _byte_statistics(difference),
        "channels": {
            name: _byte_statistics(difference[..., channel]) for channel, name in enumerate("RGB")
        },
        "per_exposure": [_byte_statistics(frame) for frame in difference],
        "absolute_byte_histogram": np.bincount(np.abs(difference).ravel(), minlength=256).tolist(),
        "spatial": {
            "nonzero_locations": int(np.count_nonzero(np.any(difference != 0, axis=(0, 3)))),
            "frame_pixels_any_channel_different": int(
                np.count_nonzero(np.any(difference != 0, axis=3))
            ),
            "grid_4x4": grid,
            "border_width_pixels": border_width,
            "border": region(border),
            "interior": region(~border),
            "gradient_definition": (
                "upper-middle Python input, sigma2 grayscale gradient "
                ">= 80th percentile (ties included)"
            ),
            "gradient_threshold": threshold,
            "high_gradient": region(high_gradient),
            "lower_gradient": region(~high_gradient),
        },
        "fixed_crops": crop_results,
    }


def fusion_error_decomposition(
    python_fused: np.ndarray, runtime_fused: np.ndarray, author_fused: np.ndarray
) -> dict:
    """E = A + D, so MSE(E)=MSE(A)+MSE(D)+2mean(A*D); PSNR is not additive."""
    algorithm = runtime_fused.astype(np.float64) - author_fused.astype(np.float64)
    decoder = python_fused.astype(np.float64) - runtime_fused.astype(np.float64)
    total = python_fused.astype(np.float64) - author_fused.astype(np.float64)
    mse_algorithm = float(np.mean(algorithm**2))
    mse_decoder = float(np.mean(decoder**2))
    mse_total = float(np.mean(total**2))
    cross = float(2 * np.mean(algorithm * decoder))
    return {
        "definition": "A=F(runtime bytes)-author; D=F(Python bytes)-F(runtime bytes); E=A+D",
        "mse_algorithm": mse_algorithm,
        "mse_decoder_propagated": mse_decoder,
        "mse_total": mse_total,
        "cross_term": cross,
        "mse_identity_residual": mse_total - (mse_algorithm + mse_decoder + cross),
        "array_identity_max_abs": float(np.max(np.abs(total - algorithm - decoder))),
        "algorithm_psnr_db": stats(runtime_fused, author_fused)["psnr_db"],
        "decoder_propagated_psnr_db": stats(python_fused, runtime_fused)["psnr_db"],
        "total_psnr_db": stats(python_fused, author_fused)["psnr_db"],
        "energy_fractions": (
            {
                "algorithm": mse_algorithm / mse_total,
                "decoder_propagated": mse_decoder / mse_total,
                "cross_term": cross / mse_total,
            }
            if mse_total
            else None
        ),
    }


def load_references(output: Path = OUTPUT) -> dict[str, dict]:
    """Read only runtime-isolated exports; never silently consume legacy reference/."""
    references = {}
    for runtime in ("octave", "matlab"):
        path = output / ("reference_" + runtime) / "reference.mat"
        if not path.exists():
            continue
        ref = loadmat(path, simplify_cells=True)
        if str(ref["runtime_name"]).lower() != runtime:
            raise ValueError("reference runtime does not match its output directory")
        check = float(ref["export_check_max_abs"])
        if str(ref["pin"]).strip() != PIN or not np.isfinite(check) or not 0 <= check < 1e-12:
            raise ValueError("reference export failed its pin or reconstruction verification")
        image = np.asarray(ref["I"])
        if image.ndim != 4 or image.shape[2] != 3 or not np.isfinite(image).all():
            raise ValueError("invalid exported RGB stack")
        for name in ("C", "S", "E", "W"):
            array = np.asarray(ref[name])
            if array.shape != (*image.shape[:2], image.shape[3]) or not np.isfinite(array).all():
                raise ValueError("invalid exported cue/weight map")
        if np.asarray(ref["R"]).shape != image.shape[:3] or not np.isfinite(ref["R"]).all():
            raise ValueError("invalid exported fused image")
        ref["_path"] = path
        references[runtime] = ref
    return references


def reference_command(runtime: str, executable: Path) -> list[str]:
    """Use each runtime's native noninteractive protocol, without a shell."""
    if runtime == "octave":
        flags = ["--no-gui", "--quiet", "--eval"]
    elif runtime == "matlab":
        flags = ["-batch"]
    else:
        raise ValueError("unknown reference runtime")
    return [str(executable), *flags, "addpath('matlab'); m2_reference"]


def run_reference(runtime: str, executable: Path) -> None:
    """Regenerate a runtime-specific reference, log and current availability record."""
    command = reference_command(runtime, executable)
    directory = OUTPUT / ("reference_" + runtime)
    directory.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    (directory / "driver.log").write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode != 0 or "reference_export=PASS" not in result.stdout:
        raise RuntimeError("reference driver failed; inspect the runtime-specific driver log")
    if not (directory / "reference.mat").is_file():
        raise RuntimeError("successful driver did not provide its reference export")
    if runtime == "matlab":
        path = OUTPUT / "matlab_availability.json"
        availability = json.loads(path.read_text(encoding="utf-8"))
        availability.update(
            {
                "created_utc": datetime.now(UTC).isoformat(),
                "author_driver_exit": result.returncode,
                "source_driver_sha256": sha256(ROOT / "matlab" / "m2_reference.m"),
                "reference_mat_sha256": sha256(directory / "reference.mat"),
            }
        )
        path.write_text(json.dumps(availability, indent=2) + "\n", encoding="utf-8")


def cross_runtime_agreement(references: dict[str, dict]) -> dict:
    """Compare native arrays directly; this does not hold grayscale conventions fixed."""
    if not {"matlab", "octave"} <= references.keys():
        return {}
    matlab, octave = references["matlab"], references["octave"]
    if list(np.atleast_1d(matlab["file_names"])) != list(np.atleast_1d(octave["file_names"])):
        raise ValueError("native runtime exposure order differs")
    return {
        name: stats(matlab[key], octave[key])
        for name, key in [
            ("decoded_rgb", "I"),
            ("contrast", "C"),
            ("saturation", "S"),
            ("exposedness", "E"),
            ("weights", "W"),
            ("fused", "R"),
        ]
    }


def opencv_cue_trace(stack: np.ndarray) -> dict:
    """Source-backed float32 cue trace for diagnosing the second reference only.

    merge.cpp:207-250; scalar /= is convertTo(1/s) (operations.hpp:312),
    with float32 scale coefficients (convert_scale.simd.hpp:212-219, 32f entry).
    This diagnostic does not change the package's float64 accumulation policy.
    """
    products, contrasts, saturations, exposures = [], [], [], []
    for image in stack:
        scaled = (image * np.float32(255)) * np.float32(1 / 255)
        channels = cv2.split(scaled)
        gray = cv2.cvtColor(scaled, cv2.COLOR_RGB2GRAY)
        contrast = np.abs(cv2.Laplacian(gray, cv2.CV_32F))
        mean = np.zeros_like(gray)
        for channel in channels:
            mean = cv2.add(mean, channel)
        mean *= np.float32(1 / 3)  # Source convertTo scale, not elementwise division.
        saturation = np.zeros_like(gray)
        exposedness = np.ones_like(gray)
        for channel in channels:
            deviation = cv2.subtract(channel, mean)
            saturation = cv2.add(saturation, cv2.pow(deviation, 2.0))
            squared = cv2.pow(cv2.subtract(channel, 0.5), 2.0)
            exposedness = cv2.multiply(
                exposedness, cv2.exp(squared * np.float32(-1 / np.float32(0.08)))
            )
        saturation = cv2.sqrt(saturation)
        products.append(
            cv2.add(cv2.multiply(cv2.multiply(contrast, saturation), exposedness), 1e-12)
        )
        contrasts.append(contrast)
        saturations.append(saturation)
        exposures.append(exposedness)
    denominator = np.zeros_like(products[0])
    for product in products:
        denominator = cv2.add(denominator, product)
    return {
        "weights": np.stack([cv2.divide(product, denominator) for product in products]),
        "contrast": np.stack(contrasts),
        "saturation": np.stack(saturations),
        "exposedness": np.stack(exposures),
    }


def precision_diagnostic(stack: np.ndarray, library: np.ndarray) -> tuple[dict, np.ndarray]:
    trace = opencv_cue_trace(stack)
    options = {
        "grayscale_weights": (0.299, 0.587, 0.114),
        "contrast_border": "reflect101",
        "saturation_scale": float(np.sqrt(3)),
    }
    own_weights = normalized_weights(stack, **options)
    own_maps = quality_maps(stack, **options)
    delta = np.max(np.abs(own_weights - trace["weights"]), axis=0)
    where = np.unravel_index(np.argmax(delta), delta.shape)
    achromatic = np.all(stack == stack[..., :1], axis=-1)
    false_saturation = np.any(achromatic & (trace["saturation"] > 0), axis=0)
    reconstructed = blend(
        stack,
        trace["weights"],
        levels=default_levels(stack.shape[1:3], rule="opencv"),
        pyramid_border="reflect101",
        expansion="opencv",
        clip=False,
    )
    details = {
        "independent_pyramids_with_library_arithmetic_weights": stats(reconstructed, library),
        "double_vs_float32_weights": stats(own_weights, trace["weights"]),
        "pixels_with_weight_difference_above_0_01": int(np.sum(delta > 0.01)),
        "pixels_with_float32_saturation_on_achromatic_inputs": int(false_saturation.sum()),
        "large_weight_difference_on_false_saturation_pixels": int(
            np.sum((delta > 0.01) & false_saturation)
        ),
        "max_weight_difference_y_x": [int(v) for v in where],
        "input_rgb_at_max": stack[:, where[0], where[1]].tolist(),
        "saturation_float64_at_max": own_maps["saturation"][:, where[0], where[1]].tolist(),
        "saturation_float32_at_max": trace["saturation"][:, where[0], where[1]].tolist(),
        "weights_float64_at_max": own_weights[:, where[0], where[1]].tolist(),
        "weights_float32_at_max": trace["weights"][:, where[0], where[1]].tolist(),
        "explanation": (
            "Float32 mean/gray arithmetic changes tiny cue values near epsilon. "
            "A nonzero saturation residual on equal RGB channels can dominate the 1e-12 guard. "
            "Using the source-backed library-arithmetic weight trace with our independent "
            "pyramids isolates the residual; default double arithmetic is retained."
        ),
    }
    return details, reconstructed


def comparison_markdown(result: dict) -> str:
    lines = [
        "## Numerical agreement",
        "",
        "Raw, unclipped RGB; data_range=1. PSNR measures implementation agreement only.",
        "",
        "| Comparison | Max absolute difference | PSNR (dB) |",
        "|---|---:|---:|",
    ]
    for row in result["summary"]:
        psnr = row["psnr_db"]
        value = psnr if isinstance(psnr, str) else f"{psnr:.3f}"
        lines.append(f"| {row['comparison']} | {row['max_abs']:.9g} | {value} |")
    lines += [
        "",
        f"Author-reference execution: **{result['author_reference']['status']}**.",
        result["author_reference"].get("reason", ""),
        "",
    ]
    if result["author_reference"].get("runtime"):
        lines += [f"Runtime: {result['author_reference']['runtime']}.", ""]
    if result["intermediates"]:
        lines += [
            "| Author comparison | Exposure | Max absolute difference | PSNR (dB) |",
            "|---|---|---:|---:|",
        ]
        for row in result["intermediates"]:
            psnr = row["psnr_db"]
            value = psnr if isinstance(psnr, str) else f"{psnr:.3f}"
            lines.append(
                f"| {row['comparison']} | {row['exposure']} | {row['max_abs']:.9g} | {value} |"
            )
        lines += [""]
    return "\n".join(lines)


def compare() -> dict:
    cv2.setNumThreads(1)  # Deterministic runner setting; package functions do not mutate it.
    stack, records = load_sample()
    manifest = sample_manifest(stack, records)  # Must precede every sample fusion call.
    prov = provenance(manifest)
    options = {
        "contrast_weight": 1.0,
        "saturation_weight": 1.0,
        "exposure_weight": 1.0,
        "sigma": 0.2,
        "epsilon": 1e-12,
        "clip": False,
    }
    own = fuse(stack, **options)
    library = merge_mertens(stack, clip=False)
    summary = [{"comparison": "Author conventions vs OpenCV", **stats(own, library)}]
    # Source-determined cumulative changes, fixed before the first output.
    changes = [
        ("grayscale", {"grayscale_weights": (0.299, 0.587, 0.114)}),
        ("contrast border", {"contrast_border": "reflect101"}),
        ("saturation scale", {"saturation_scale": float(np.sqrt(3))}),
        ("total levels", {"levels": default_levels(stack.shape[1:3], rule="opencv")}),
        ("reduction border", {"pyramid_border": "reflect101"}),
        ("expansion border", {"expansion": "opencv"}),
    ]
    cumulative = dict(options)
    progression = []
    for name, change in changes:
        cumulative.update(change)
        matched = fuse(stack, **cumulative)
        progression.append(
            {"change": name, "parameters": dict(cumulative), **stats(matched, library)}
        )
    summary.append({"comparison": "OpenCV conventions vs OpenCV", **stats(matched, library)})
    diagnostic, traced = precision_diagnostic(stack, library)
    summary.append(
        {
            "comparison": "Independent pyramids + library-arithmetic weights vs OpenCV",
            **stats(traced, library),
        }
    )
    intermediate_rows = []
    references = load_references()
    author_results = {}
    author_precision = {}
    decoder_experiments = {}
    arrays = {
        "ours_author_conventions": own,
        "opencv": library,
        "ours_opencv_conventions": matched,
        "ours_with_library_arithmetic_weights": traced,
    }
    for runtime, ref in references.items():
        ref_stack = np.transpose(ref["I"], (3, 0, 1, 2)).astype(np.float32)
        names = [str(n) for n in np.atleast_1d(ref["file_names"])]
        if names != [r["file"] for r in records] or ref_stack.shape != stack.shape:
            raise RuntimeError("reference sample manifest differs")
        coeffs = tuple(float(n) for n in np.ravel(ref["coefficients"]))
        author_options = {**options, "grayscale_weights": coeffs}
        maps = quality_maps(ref_stack, grayscale_weights=coeffs)
        weights = normalized_weights(ref_stack, grayscale_weights=coeffs)
        for key, ref_key in [
            ("contrast", "C"),
            ("saturation", "S"),
            ("exposedness", "E"),
            ("weights", "W"),
        ]:
            actual = weights if key == "weights" else maps[key]
            expected = np.transpose(ref[ref_key], (2, 0, 1))
            for k, name in enumerate(names):
                intermediate_rows.append(
                    {
                        "comparison": runtime + "/" + key,
                        "exposure": name,
                        **stats(actual[k], expected[k]),
                    }
                )
        author_fused = fuse(ref_stack, **author_options)
        agreement = stats(author_fused, ref["R"])
        author_precision[runtime] = author_precision_experiment(ref, author_fused)
        summary.append({"comparison": runtime + ": runtime bytes vs author output", **agreement})
        summary.append(
            {
                "comparison": runtime + ": Python JPEG decode vs runtime decoded RGB",
                **stats(stack, np.transpose(ref["I"], (3, 0, 1, 2))),
            }
        )
        decoded_fused = fuse(stack, **author_options)
        decoder_experiments[runtime] = {
            "input": decoder_error_statistics(
                np.rint(stack.astype(np.float64) * 255).astype(np.uint8),
                np.rint(np.transpose(ref["I"], (3, 0, 1, 2)) * 255).astype(np.uint8),
                manifest["crops_fixed_before_fusion"],
            ),
            "fusion": fusion_error_decomposition(decoded_fused, author_fused, ref["R"]),
        }
        summary.append(
            {
                "comparison": runtime + ": Python JPEG fusion vs author output",
                **stats(decoded_fused, ref["R"]),
            }
        )
        author_results[runtime] = {
            "status": "executed",
            "runtime": f"{ref['runtime_name']} {ref['runtime_version']}",
            "runtime_release": str(ref.get("runtime_release", "not recorded")),
            "image_package_version": str(ref.get("image_package_version", "not recorded")),
            "reference_path": ref["_path"].relative_to(ROOT).as_posix(),
            "reference_mat_sha256": sha256(ref["_path"]),
            "grayscale_weights": coeffs,
            "export_check_max_abs": float(ref["export_check_max_abs"]),
            "target_60db_met": agreement["psnr_db"] == "inf" or agreement["psnr_db"] >= 60,
        }
        arrays.update(
            {runtime + "_ours_on_runtime_bytes": author_fused, runtime + "_author": ref["R"]}
        )
    author = {
        "status": "executed" if author_results else "not available",
        "runtime": "; ".join(ref["runtime"] for ref in author_results.values()),
        "runtimes": list(author_results),
    }
    prov["reference_runtimes"] = author_results
    availability_path = OUTPUT / "matlab_availability.json"
    if availability_path.exists():
        prov["matlab_availability"] = json.loads(availability_path.read_text(encoding="utf-8"))
    result = {
        "provenance": prov,
        "parameters_author_profile": options,
        "parameters_opencv_profile": cumulative,
        "summary": summary,
        "cumulative_opencv_changes": progression,
        "intermediates": intermediate_rows,
        "author_reference": author,
        "author_references": author_results,
        "cross_runtime_agreement": cross_runtime_agreement(references),
        "author_precision_experiments": author_precision,
        "decoder_experiments": decoder_experiments,
        "precision_diagnostic": diagnostic,
        "raw_ranges": {
            name: {
                "min": float(a.min()),
                "max": float(a.max()),
                "outside_fraction": float(np.mean((a < 0) | (a > 1))),
            }
            for name, a in arrays.items()
        },
    }
    destination = OUTPUT / "comparison"
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "comparison.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    (destination / "comparison.md").write_text(comparison_markdown(result), encoding="utf-8")
    np.savez_compressed(destination / "arrays.npz", **arrays)
    rows = [dict(exposure="all", **row) for row in summary] + intermediate_rows
    with (destination / "differences.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "comparison",
                "exposure",
                "max_abs",
                "rmse",
                "psnr_db",
                "data_range",
                "elements",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)
    print("comparison=PASS")
    print(
        "author_reference="
        + (
            "PASS"
            if author_results and all(r["target_60db_met"] for r in author_results.values())
            else "UNAVAILABLE"
            if not author_results
            else "CHECK"
        )
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-octave", action="store_true")
    parser.add_argument("--run-matlab", action="store_true")
    parser.add_argument(
        "--matlab-executable",
        type=Path,
        default=Path("C:/Program Files/MATLAB/R2026b/bin/matlab.exe"),
    )
    parser.add_argument(
        "--octave-executable",
        type=Path,
        default=Path("C:/Program Files/GNU Octave/Octave-11.3.0/mingw64/bin/octave-cli.exe"),
    )
    args = parser.parse_args()
    if args.run_octave:
        run_reference("octave", args.octave_executable)
    if args.run_matlab:
        run_reference("matlab", args.matlab_executable)
    compare()


if __name__ == "__main__":
    main()
