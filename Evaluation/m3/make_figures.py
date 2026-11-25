"""Regenerate three fixed-crop demonstrations and warmed per-MP CPU timings."""

import argparse
import inspect
from time import perf_counter

import numpy as np
from common import HERE, OUT, ROOT, provenance, sample, save_json, sha256
from PIL import Image, ImageDraw

from mef.fusion.spd_mef import fuse


def draw(panels, crops, path):
    """Fixed source crop pixels are pasted 1:1; only overviews are resized."""
    columns = min(3, len(panels))
    rows = (len(panels) + columns - 1) // columns
    canvas = Image.new("RGB", (156 * columns, 208 * rows), "white")
    pen = ImageDraw.Draw(canvas)
    for index, (label, array) in enumerate(panels.items()):
        x = index % columns * 156
        y = index // columns * 208
        if array.ndim == 2:
            array = np.repeat(array[..., None], 3, axis=-1)
        rgb = Image.fromarray(np.round(np.clip(array, 0, 1) * 255).astype(np.uint8))
        pen.text((x + 5, y + 4), label, fill="black")
        canvas.paste(rgb.resize((128, 86), Image.Resampling.BOX), (x + 14, y + 23))
        for j, crop in enumerate(crops.values()):
            if (crop["width"], crop["height"]) != (64, 64):
                raise RuntimeError("expected frozen 64px crops")
            box = (crop["x"], crop["y"], crop["x"] + 64, crop["y"] + 64)
            canvas.paste(rgb.crop(box), (x + 5 + j * 76, y + 132))
            pen.text((x + 5 + j * 76, y + 115), "Change " + str(j + 1), fill="black")
    canvas.save(path, optimize=True, compress_level=9)
    with Image.open(path) as verify:
        verify.verify()
    if path.stat().st_size >= 400_000:
        raise RuntimeError("figure exceeds per-file size limit")
    return {
        "file": path.relative_to(ROOT).as_posix(),
        "bytes": path.stat().st_size,
        "sha256": sha256(path),
        "pixels": list(canvas.size),
        "crop_scale": "1 source pixel = 1 PNG pixel",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if args.repeats < 2:
        raise ValueError("at least two repeats required")
    stack, manifest = sample()
    p = provenance(manifest)
    defaults = {
        name: value.default
        for name, value in inspect.signature(fuse).parameters.items()
        if value.default is not inspect.Parameter.empty
    }
    configurations = [(1, 21), (4, 21), (8, 21), (4, 11), (4, 31)]
    arrays, timings = {}, []
    for variant in ["baseline", "robust"]:
        for exponent, size in configurations:
            kwargs = {"variant": variant, "p": exponent, "patch_size": size, "stride": 2}
            warm = fuse(stack, **kwargs)
            samples = []
            for _ in range(args.repeats):
                begin = perf_counter()
                fused = fuse(stack, **kwargs)
                samples.append(perf_counter() - begin)
                if not np.array_equal(fused, warm):
                    raise RuntimeError("determinism check failed")
            arrays[f"{variant}_p{exponent}_n{size}"] = fused
            mp = stack.shape[1] * stack.shape[2] / 1e6
            timings.append(
                {
                    "variant": variant,
                    "p": exponent,
                    "patch_size": size,
                    "stride": 2,
                    "samples_seconds": samples,
                    "mean_seconds": float(np.mean(samples)),
                    "std_seconds": float(np.std(samples, ddof=1)),
                    "mean_seconds_per_mp": float(np.mean(samples) / mp),
                    "std_seconds_per_mp": float(np.std(samples, ddof=1) / mp),
                }
            )
            print(f"timing_configurations={len(timings)}", flush=True)
    robust, info = fuse(stack, return_intermediates=True)
    if not np.array_equal(robust, arrays["robust_p4_n21"]):
        raise RuntimeError("intermediate export changes fusion")
    maps = {}
    radius = 10
    for i in range(3):
        maps["Input " + str(i + 1)] = stack[i]
    for i in range(3):
        canvas = np.full(stack.shape[1:3], 0.5)
        canvas[radius:-radius, radius:-radius] = info["consistency"][i]
        maps["Consistency " + str(i + 1)] = canvas
    combined = {
        "Reference input": stack[1],
        "Baseline": arrays["baseline_p4_n21"],
        "Robust": robust,
    }
    parameters = {
        "p=" + str(exponent) + " N=21": arrays[f"robust_p{exponent}_n21"] for exponent in [1, 4, 8]
    }
    parameters.update({"p=4 N=" + str(size): arrays[f"robust_p4_n{size}"] for size in [11, 21, 31]})
    # Keep the duplicate default panel in both sweeps with distinct descriptive labels.
    parameters = {
        "p=1 N=21": arrays["robust_p1_n21"],
        "p=4 N=21 (p)": arrays["robust_p4_n21"],
        "p=8 N=21": arrays["robust_p8_n21"],
        "p=4 N=11": arrays["robust_p4_n11"],
        "p=4 N=21 (N)": arrays["robust_p4_n21"],
        "p=4 N=31": arrays["robust_p4_n31"],
    }
    folder = HERE / "figures"
    folder.mkdir(exist_ok=True)
    figures = [
        draw(panels, manifest["crops"], folder / name)
        for panels, name in [
            (maps, "consistency.png"),
            (combined, "fusion.png"),
            (parameters, "parameters.png"),
        ]
    ]
    if sum(path.stat().st_size for path in folder.glob("*.png")) >= 2_000_000:
        raise RuntimeError("total figure limit exceeded")
    np.savez_compressed(
        OUT / "demonstration_arrays.npz", **arrays, **{"map_" + name: a for name, a in maps.items()}
    )
    save_json(
        OUT / "demonstrations.json",
        {
            "provenance": p,
            "defaults": defaults,
            "figures": figures,
            "timings": timings,
            "protocol": {
                "repeats": args.repeats,
                "warmup_runs_per_configuration": 1,
                "std_ddof": 1,
                "clock": "perf_counter wall seconds",
                "excludes": "I/O, resize, render, save; includes public validation and matching",
                "input_megapixels": stack.shape[1] * stack.shape[2] / 1e6,
                "stride": "fixed 2 to isolate patch size; does not follow paper floor(N/10)",
                "seed": None,
                "timing_scope": "CPU only, OpenCV one thread; other load uncontrolled",
            },
        },
    )
    lines = [
        "# Warm CPU timings — one unique three-exposure sample",
        "",
        "Five repeats after one warm-up per configuration; mean ± sample SD (ddof=1).",
        "No resize; 1024×690 (0.70656 MP/image). Timing excludes I/O/render/save.",
        "",
        "| Variant | p | N | Stride | Seconds | Seconds / MP |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in timings:
        lines.append(
            f"| {row['variant']} | {row['p']} | {row['patch_size']} | 2 | "
            f"{row['mean_seconds']:.5f} ± {row['std_seconds']:.5f} | "
            f"{row['mean_seconds_per_mp']:.5f} ± {row['std_seconds_per_mp']:.5f} |"
        )
    lines += [
        "",
        "Full hardware/versions/config/source/input provenance and raw timing samples:",
        "results/m3/demonstrations.json. Outputs are demonstrations, not quality rankings.",
        "Regenerate: uv run python Evaluation/m3/make_figures.py",
        "",
    ]
    (HERE / "TIMING.md").write_text("\n".join(lines), encoding="utf-8")
    print("demonstrations=PASS")


if __name__ == "__main__":
    main()
