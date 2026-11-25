"""Regenerate demonstration PNGs and a warm-up/repeated timing table.

Run: uv run python Evaluation/m2/make_figures.py
Only the pinned four-image sample is used. Comparison helpers load JPEG BGR -> RGB
at the reproduction I/O boundary. All PNG crops occupy exactly one display pixel
per source pixel; overview thumbnails alone are resized. No figure is hand-edited.
"""

import argparse
import json
from pathlib import Path
from time import perf_counter

import cv2
import matplotlib
import numpy as np
from scipy.ndimage import gaussian_filter

matplotlib.use("Agg")
from compare_reference import OUTPUT, ROOT, load_sample, provenance, sample_manifest, sha256
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from PIL import Image

from mef.fusion.mertens import blend_pyramids, fuse, normalized_weights
from mef.fusion.pyramid import default_levels, laplacian_pyramid

FIGURES = ROOT / "Evaluation" / "m2" / "figures"


def draw_panels(panels: dict[str, np.ndarray], crops: dict, path: Path) -> dict:
    """Lay out fixed-size pixel axes so 64px crops are exactly 64px in the PNG."""
    column, height, dpi = 210, 358, 100
    width = column * len(panels)
    figure = Figure(figsize=(width / dpi, height / dpi), dpi=dpi, facecolor="white")
    canvas = FigureCanvasAgg(figure)
    crop_axes = []
    texts = []
    for index, (name, array) in enumerate(panels.items()):
        left = index * column
        texts.append(
            figure.text(
                (left + column / 2) / width,
                1 - 15 / height,
                name,
                ha="center",
                va="center",
                fontsize=10,
            )
        )
        display = np.round(np.clip(array, 0, 1) * 255).astype(np.uint8)
        overview = cv2.resize(display, (176, 117), interpolation=cv2.INTER_AREA)
        axis = figure.add_axes(
            [(left + 17) / width, (height - 24 - 117) / height, 176 / width, 117 / height]
        )
        axis.imshow(overview, interpolation="nearest", aspect="auto")
        axis.set_axis_off()
        texts.append(
            figure.text(
                (left + column / 2) / width,
                1 - 165 / height,
                "Fixed 100% input-selected crops",
                ha="center",
                fontsize=7,
            )
        )
        labels = {
            "highlight": "Highlight",
            "shadow": "Shadow",
            "texture": "Texture",
            "static_boundary": "Static edge",
        }
        for j, (crop_name, crop) in enumerate(crops.items()):
            x, y = crop["x"], crop["y"]
            crop_width, crop_height = crop["width"], crop["height"]
            origin_x = left + 16 + (j % 2) * 106
            origin_y = 185 + (j // 2) * 94
            texts.append(
                figure.text(
                    origin_x / width,
                    1 - (origin_y - 5) / height,
                    labels[crop_name],
                    fontsize=7,
                    ha="left",
                )
            )
            axis = figure.add_axes(
                [
                    origin_x / width,
                    (height - origin_y - crop_height) / height,
                    crop_width / width,
                    crop_height / height,
                ]
            )
            axis.imshow(
                display[y : y + crop_height, x : x + crop_width],
                interpolation="nearest",
                aspect="auto",
            )
            axis.set_axis_off()
            crop_axes.append((axis, crop_width, crop_height))
    canvas.draw()
    renderer = canvas.get_renderer()
    for axis, expected_width, expected_height in crop_axes:
        bounds = axis.get_window_extent(renderer)
        assert abs(bounds.width - expected_width) < 1e-8
        assert abs(bounds.height - expected_height) < 1e-8
    for text in texts:
        box = text.get_window_extent(renderer)
        assert box.x0 >= 0 and box.y0 >= 0 and box.x1 <= width and box.y1 <= height
    figure.savefig(
        path,
        dpi=dpi,
        facecolor="white",
        metadata={"Software": "m2 make_figures.py"},
        pil_kwargs={"optimize": True, "compress_level": 9},
    )
    figure.clear()
    with Image.open(path) as image:
        image.verify()
    with Image.open(path) as image:
        assert image.size == (width, height)
        assert np.asarray(image).std() > 10
    size = path.stat().st_size
    if size >= 400_000:
        raise RuntimeError("figure exceeds the committed per-file size limit")
    return {
        "file": path.relative_to(ROOT).as_posix(),
        "bytes": size,
        "sha256": sha256(path),
        "pixels": [width, height],
        "encoding": "8-bit RGB display clipping/rounding; PNG lossless; no palette reduction",
        "crop_scale": "1 source pixel = 1 PNG pixel; overviews alone resized",
    }


def timing_markdown(result: dict) -> str:
    lines = [
        "## Timing",
        "",
        "Seconds, mean ± sample standard deviation; four exposures at each size.",
        "",
        "| Width × height | MP/image | Init | Cached update | Init + update | Uncached total |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in result["timings"]:
        values = [
            f"{row[key]['mean_seconds']:.4f} ± {row[key]['std_seconds']:.4f}"
            for key in ("init", "update", "init_plus_update", "uncached_total")
        ]
        lines.append(
            f"| {row['width']} × {row['height']} | {row['width'] * row['height'] / 1e6:.3f} | "
            + " | ".join(values)
            + " |"
        )
    return "\n".join(lines) + "\n"


def time_fusion(stack: np.ndarray, repeats: int) -> list[dict]:
    if repeats < 2:
        raise ValueError("at least two repeats required to estimate standard deviation")
    rows = []
    # Paper Table 1's approximate half/one/two-MP geometry; retain the four actual
    # sample exposures, rather than duplicating them to mimic its three/seven counts.
    for width, height in [(864, 576), (1227, 818), (1728, 1152)]:
        resized = np.stack(
            [cv2.resize(image, (width, height), interpolation=cv2.INTER_LINEAR) for image in stack]
        ).astype(np.float32)
        values = {key: [] for key in ("init", "update", "init_plus_update", "uncached_total")}
        for repeat in range(repeats + 1):  # First complete iteration is warm-up, excluded.
            begin = perf_counter()
            pyramids = [laplacian_pyramid(image.astype(np.float64)) for image in resized]
            after_init = perf_counter()
            weights = normalized_weights(resized)
            cached = blend_pyramids(pyramids, weights, clip=False)
            after_update = perf_counter()
            # Drop cached work arrays before uncached timing to bound memory use.
            del pyramids, weights
            begin_total = perf_counter()
            uncached = fuse(resized, clip=False)
            after_total = perf_counter()
            if not np.allclose(cached, uncached, rtol=0, atol=1e-6):
                raise RuntimeError("cached and uncached fusion differ")
            if repeat > 0:
                values["init"].append(after_init - begin)
                values["update"].append(after_update - after_init)
                values["init_plus_update"].append(after_update - begin)
                values["uncached_total"].append(after_total - begin_total)
            del cached, uncached
        rows.append(
            {
                "width": width,
                "height": height,
                "exposures": len(stack),
                "total_levels": default_levels((height, width)),
                **{
                    key: {
                        "mean_seconds": float(np.mean(samples)),
                        "std_seconds": float(np.std(samples, ddof=1)),
                        "samples_seconds": samples,
                    }
                    for key, samples in values.items()
                },
            }
        )
        print(f"timing_resolution_{len(rows)}=PASS")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--skip-timings", action="store_true", help="regenerate PNGs only")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    stack, records = load_sample()
    manifest = sample_manifest(stack, records)  # Freeze crops before computing outputs.
    crops = manifest["crops_fixed_before_fusion"]
    FIGURES.mkdir(parents=True, exist_ok=True)
    output = OUTPUT / "demonstrations"
    output.mkdir(parents=True, exist_ok=True)
    weights = normalized_weights(stack)
    plain = np.sum(stack.astype(np.float64) * weights[..., None], axis=0).astype(np.float32)
    blurred = gaussian_filter(weights.astype(np.float64), sigma=(0, 16, 16), mode="reflect")
    blurred /= np.sum(blurred, axis=0, dtype=np.float64)
    gaussian = np.sum(stack.astype(np.float64) * blurred[..., None], axis=0).astype(np.float32)
    all_cues = fuse(stack, clip=False)
    seams = {
        "Per-pixel weights": plain,
        "Gaussian weights (σ=16)": gaussian,
        f"Pyramid ({default_levels(stack.shape[1:3])} levels)": all_cues,
    }
    cues = {
        "Contrast only": fuse(stack, saturation_weight=0, exposure_weight=0, clip=False),
        "Saturation only": fuse(stack, contrast_weight=0, exposure_weight=0, clip=False),
        "Exposedness only": fuse(stack, contrast_weight=0, saturation_weight=0, clip=False),
        "All three cues": all_cues,
    }
    depths = {
        f"{level} total levels": fuse(stack, levels=level, clip=False)
        for level in [
            1,
            3,
            5,
            default_levels(stack.shape[1:3]),
            default_levels(stack.shape[1:3]) + 1,
        ]
    }
    info = [
        draw_panels(panels, crops, FIGURES / filename)
        for panels, filename in [(seams, "seams.png"), (cues, "cues.png"), (depths, "depth.png")]
    ]
    if sum(path.stat().st_size for path in FIGURES.glob("*.png")) >= 2_000_000:
        raise RuntimeError("figure directory exceeds the total committed size limit")
    arrays = {
        **{"seams_" + name: a for name, a in seams.items()},
        **{"cues_" + name: a for name, a in cues.items()},
        **{"depth_" + name: a for name, a in depths.items()},
    }
    np.savez_compressed(output / "arrays.npz", **arrays)
    metadata = {
        "provenance": provenance(manifest),
        "figures": info,
        "parameters": {
            "cue_exponents": [1, 1, 1],
            "sigma": 0.2,
            "epsilon": 1e-12,
            "default_levels": default_levels(stack.shape[1:3]),
            "depth_sweep_total_levels": [1, 3, 5, 8, 9],
            "pyramid_border": "symmetric",
            "expansion": "author",
            "grayscale_weights": [0.298936, 0.587043, 0.114021],
            "contrast_border": "replicate",
            "gaussian_weight_sigma_pixels": 16,
        },
        "display_policy": "raw arrays retained in NPZ; clip/round to 8-bit only for PNGs",
        "raw_panel_ranges": {
            name: {
                "min": float(a.min()),
                "max": float(a.max()),
                "outside_fraction": float(np.mean((a < 0) | (a > 1))),
            }
            for name, a in arrays.items()
        },
    }
    (output / "figures.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print("figures=PASS")
    if not args.skip_timings:
        result = {
            "provenance": provenance(manifest),
            "parameters": metadata["parameters"],
            "protocol": {
                "repeats": args.repeats,
                "warmup_complete_iterations": 1,
                "standard_deviation_ddof": 1,
                "clock": "perf_counter wall seconds",
                "resize": "OpenCV bilinear before timing; exact paper Table-1 geometries",
                "exposures": "four actual sample exposures; upsampled, not new detail",
                "init": "four independent Laplacian pyramids in float64",
                "update": (
                    "cues, weights, Gaussian weight pyramids, blend and collapse; "
                    "cached image pyramids"
                ),
                "uncached_total": (
                    "public fuse including validation and dtype conversion; excludes I/O/resize"
                ),
                "hardware_scope": "CPU only; OpenCV one thread; other process load uncontrolled",
            },
            "timings": time_fusion(stack, args.repeats),
        }
        (output / "timings.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        (output / "timings.md").write_text(timing_markdown(result), encoding="utf-8")


if __name__ == "__main__":
    main()
