"""Native intermediate agreement; PSNR is implementation agreement, not quality."""

import argparse
import json
import subprocess
import sys
from time import perf_counter

import cv2
import numpy as np
from common import HERE, OUT, ROOT, provenance, sample, save_json, sha256, stats
from scipy.io import loadmat

from mef.fusion.spd_mef import disk_footprint, fuse, histogram_match


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-matlab", action="store_true")
    parser.add_argument("--run-octave", action="store_true")
    parser.add_argument("--run-precision", action="store_true")
    args = parser.parse_args()
    for name in ["matlab", "octave"]:
        if getattr(args, "run_" + name):
            subprocess.run([sys.executable, str(HERE / "run_reference.py"), name], check=True)
    if args.run_precision:
        subprocess.run([sys.executable, str(HERE / "precision_check.py")], check=True)
    stack, manifest = sample()  # Freeze input-only crops before inspecting fused arrays.
    p = provenance(manifest)
    results, arrays, checks = [], {}, {}
    for runtime in ["matlab", "octave"]:
        path = OUT / ("reference_" + runtime) / "reference.mat"
        if not path.exists():
            continue
        native = loadmat(path, simplify_cells=True)
        runtime_stack = native["I"].transpose(3, 0, 1, 2).astype(np.float32)
        decoded = stats(stack, native["I"].transpose(3, 0, 1, 2))
        checks[runtime] = {
            "runtime_name": native["runtime_name"],
            "runtime_version": native["runtime_version"],
            "image_version": native["image_version"],
            "mat_sha256": sha256(path),
            "input_agreement": decoded,
            "native_seconds": {
                key: float(native[key]) for key in ["robust_seconds", "baseline_seconds"]
            },
        }
        if runtime == "matlab" and float(native["unchanged_check"]) != 0:
            raise RuntimeError("native instrumentation check did not pass")
        for variant in ["baseline", "robust"]:
            begin = perf_counter()
            fused, info = fuse(runtime_stack, variant=variant, return_intermediates=True)
            checks[runtime][variant + "_python_seconds"] = perf_counter() - begin
            arrays[runtime + "_" + variant] = fused
            results.append(
                {
                    "runtime": runtime,
                    "variant": variant,
                    "array": "fused",
                    **stats(fused, native[variant]),
                }
            )
            ref = native["info_b" if variant == "baseline" else "info_r"]
            for key in ["local_mean", "sigma"]:
                expected = np.moveaxis(ref[key], -1, 0)
                results.append(
                    {
                        "runtime": runtime,
                        "variant": variant,
                        "array": key,
                        **stats(info[key][: len(expected)], expected),
                    }
                )
            if variant == "robust":
                for key in [
                    "extended",
                    "structural",
                    "intensity",
                    "consistency",
                    "mean_weights",
                    "structure_weights",
                    "strength",
                ]:
                    expected = (
                        ref[key].transpose(3, 0, 1, 2)
                        if key == "extended"
                        else np.moveaxis(ref[key], -1, 0)
                    )
                    row = {
                        "runtime": runtime,
                        "variant": variant,
                        "array": key,
                        **stats(info[key], expected),
                    }
                    if key in ("structural", "intensity", "consistency"):
                        row["different_values"] = int(np.count_nonzero(info[key] != expected))
                    results.append(row)
                if not np.array_equal(disk_footprint(21), ref["footprint"]):
                    raise RuntimeError("native morphology footprint mismatch")
                arrays[runtime + "_consistency"] = info["consistency"][:3].astype(np.uint8)
                arrays[runtime + "_structural"] = info["structural"].astype(np.uint8)
                arrays[runtime + "_intensity"] = info["intensity"].astype(np.uint8)
        del native
    if "matlab" not in checks:
        raise RuntimeError("primary native reference missing")
    jpeg_path = ROOT / "external/MEF-SSIMd/images/Horse_SPDMEF.jpg"
    jpeg = cv2.cvtColor(cv2.imread(str(jpeg_path)), cv2.COLOR_BGR2RGB).astype(np.float64) / 255
    results.append(
        {
            "runtime": "lossy_secondary",
            "variant": "robust",
            "array": "JPEG",
            **stats(arrays["matlab_robust"], jpeg),
        }
    )
    probe = loadmat(OUT / "probe.mat", simplify_cells=True)
    probe_stats = stats(histogram_match(probe["x"], probe["y"], 256), probe["a"])
    bank = loadmat(OUT / "reference_matlab/footprints.mat", simplify_cells=True)
    footprint_checks = {
        str(int(r)): bool(np.array_equal(disk_footprint(int(r)), f))
        for r, f in zip(np.atleast_1d(bank["radii"]), bank["footprints"], strict=True)
    }
    primary = [r for r in results if r["runtime"] == "matlab" and r["array"] == "fused"]
    parity = all(r["psnr_db"] == "inf" or r["psnr_db"] >= 60 for r in primary)
    save_json(
        OUT / "comparison.json",
        {
            "provenance": p,
            "native": checks,
            "rows": results,
            "histogram_probe": probe_stats,
            "footprint_checks": footprint_checks,
            "precision_intervention": json.loads((OUT / "precision_check.json").read_text())
            if (OUT / "precision_check.json").exists()
            else None,
            "primary_fused_target_db": 60,
            "primary_parity": parity,
            "jpeg_sha256": sha256(jpeg_path),
            "jpeg_interpretation": (
                "lossy secondary agreement; JPEG and unknown upstream settings confounded"
            ),
        },
    )
    np.savez_compressed(OUT / "comparison_arrays.npz", **arrays)
    lines = [
        "# Native implementation agreement",
        "",
        "Raw exported arrays, data_range=1. PSNR measures implementation agreement, not quality.",
        "MATLAB primary; Octave approximate CDF shim; JPEG lossy secondary.",
        "",
        "| Runtime | Variant | Array | Max absolute error | PSNR dB |",
        "|---|---|---|---:|---:|",
    ]
    for row in results:
        psnr = row["psnr_db"] if row["psnr_db"] == "inf" else f"{row['psnr_db']:.6f}"
        lines.append(
            f"| {row['runtime']} | {row['variant']} | {row['array']} | "
            f"{row['max_abs']:.9g} | {psnr} |"
        )
    lines += [
        "",
        f"Primary fused >=60 dB target: {'PASS' if parity else 'MISS'}.",
        "Exact native histogram probe max error: " + str(probe_stats["max_abs"]) + ".",
        "Native disk footprint checks: " + json.dumps(footprint_checks) + ".",
        "Full statuses, native versions, times, hashes and arrays: results/m3/comparison.json",
        "and comparison_arrays.npz. Regenerate: uv run python Evaluation/m3/compare_reference.py",
        "",
    ]
    (HERE / "COMPARISON.md").write_text("\n".join(lines), encoding="utf-8")
    print("comparison=PASS" if parity else "comparison=TARGET_MISS")


if __name__ == "__main__":
    main()
