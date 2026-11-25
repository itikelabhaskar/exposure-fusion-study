"""Four-arm pilot: all PSNR/SSIM numbers are deviation from aligned fusion."""

import argparse
import json
from time import perf_counter

import cv2
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw
from pilot import HERE, OUT, ROOT, digest, inputs, save_json, transform_case
from skimage.metrics import structural_similarity

from mef.align import perturb
from mef.fusion.mertens import fuse


def diagnostics(image, aligned):
    delta = image.astype(np.float64) - aligned.astype(np.float64)
    mse = float(np.mean(delta**2, dtype=np.float64))
    gray = np.sum(image.astype(np.float64) * [0.298936, 0.587043, 0.114021], axis=-1)
    return {
        "deviation_psnr_db": "inf" if mse == 0 else float(-10 * np.log10(mse)),
        "deviation_mse": mse,
        "deviation_ssim": float(
            structural_similarity(
                aligned,
                image,
                channel_axis=-1,
                data_range=1,
                gaussian_weights=True,
                sigma=1.5,
                win_size=11,
                use_sample_covariance=False,
            )
        ),
        "laplacian_variance_diagnostic": float(
            np.var(
                cv2.Laplacian(gray, cv2.CV_64F, ksize=1, borderType=cv2.BORDER_REFLECT_101),
                dtype=np.float64,
                ddof=0,
            )
        ),
    }


def draw_examples(panels, crops, path):
    """Two input-selected 64px crops per panel at exactly 1:1 PNG scale."""
    canvas = Image.new("RGB", (150 * len(panels), 196), "white")
    draw = ImageDraw.Draw(canvas)
    for i, (name, image) in enumerate(panels.items()):
        rgb = Image.fromarray(np.round(np.clip(image, 0, 1) * 255).astype(np.uint8))
        x = 150 * i
        draw.text((x + 5, 4), name, fill="black")
        canvas.paste(rgb.resize((128, 85), Image.Resampling.BOX), (x + 11, 22))
        for j, crop_name in enumerate(["texture", "static_boundary"]):
            c = crops[crop_name]
            if (c["width"], c["height"]) != (64, 64):
                raise ValueError("this fixed pilot expects 64px input crops")
            box = (c["x"], c["y"], c["x"] + 64, c["y"] + 64)
            canvas.paste(rgb.crop(box), (x + 5 + 75 * j, 126))
            draw.text((x + 5 + 75 * j, 111), "Texture" if j == 0 else "Edge", fill="black")
    canvas.save(path, optimize=True, compress_level=9)
    if path.stat().st_size >= 400_000:
        raise RuntimeError("per-figure size limit exceeded")
    with Image.open(path) as check:
        check.verify()
    return {
        "file": path.relative_to(ROOT).as_posix(),
        "bytes": path.stat().st_size,
        "sha256": digest(path),
        "size": list(canvas.size),
        "crop_scale": "1:1",
    }


def mean_std(values):
    numeric = np.array([np.inf if v == "inf" else v for v in values], dtype=np.float64)
    if np.isinf(numeric).any():
        return "inf ± NA (exact match present)"
    return f"{numeric.mean():.5f} ± {numeric.std(ddof=1):.5f}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=type(HERE), default=HERE / "pilot.toml")
    args = parser.parse_args()
    stack, config, p = inputs(args.config)
    choice_path = OUT / "preprocessing_choice.json"
    choice = json.loads(choice_path.read_text(encoding="utf-8"))
    if choice["config_sha256"] != p["config_sha256"]:
        raise RuntimeError("registration choice belongs to a different config")
    for name, expected in choice["source_sha256"].items():
        if name.startswith(("Code/mef/align/", "Evaluation/m8/")) and digest(ROOT / name) != expected:
            raise RuntimeError("registration source changed; regenerate registration first")
    registration_data = json.loads((OUT / "registration.json").read_text(encoding="utf-8"))
    lookup = {
        (r["kind"], r["magnitude"], r["seed"], r["method"], r["preprocessing"], r["exposure"]): r
        for r in registration_data["rows"]
    }
    p["registration_sha256"] = digest(OUT / "registration.json")
    p["preprocessing_choice_sha256"] = digest(choice_path)
    p["selected_preprocessing"] = choice["chosen"]
    baseline = fuse(stack)
    aligned = perturb.crop(baseline, config["margin"])
    figures = HERE / "figures"
    figures.mkdir(exist_ok=True)
    records, images_info = [], []
    example_arrays = {}
    from pilot import cases

    for case_index, (kind, magnitude, seed) in enumerate(cases(config)):
        moving, ground = transform_case(stack, config, kind, magnitude, seed)
        shared, control_ground = transform_case(stack, config, kind, magnitude, seed, control=True)
        panels = {"Aligned": baseline}
        for arm in ("unregistered", "ecc", "feature", "control"):
            failed = 0
            matrices = np.repeat(np.eye(2, 3)[None], len(stack), axis=0)
            begin = perf_counter()
            if arm == "control":
                before_fusion = perf_counter()
                output = fuse(shared)
                fusion_time = perf_counter() - before_fusion
                output = perturb.warp(output, cv2.invertAffineTransform(control_ground[0]))
            else:
                working = moving
                if arm in ("ecc", "feature"):
                    method = "ecc_euclidean" if arm == "ecc" else "sift"
                    prep = choice["chosen"][method]
                    for exposure in range(len(stack)):
                        if exposure == config["reference_index"]:
                            continue
                        r = lookup[(kind, magnitude, seed, method, prep, exposure)]
                        matrices[exposure] = r["matrix"]
                        failed += not r["converged"]
                    working = perturb.apply(moving, matrices)
                before_fusion = perf_counter()
                output = fuse(working)
                fusion_time = perf_counter() - before_fusion
            elapsed = perf_counter() - begin
            cropped = perturb.crop(output, config["margin"])
            records.append(
                {
                    "kind": kind,
                    "magnitude": magnitude,
                    "seed": seed,
                    "arm": arm,
                    "failed_registrations": failed,
                    "fusion_seconds": fusion_time,
                    "apply_and_fusion_seconds": elapsed,
                    "forward_matrices": ground,
                    "correction_matrices": matrices,
                    "control_forward_matrices": control_ground if arm == "control" else None,
                    **diagnostics(cropped, aligned),
                }
            )
            panels[
                {"unregistered": "Raw", "ecc": "ECC", "feature": "Features", "control": "Control"}[
                    arm
                ]
            ] = output
        if seed == config["seeds"][0] and magnitude == max(
            config["translations"] if kind == "translation" else config["rotations"]
        ):
            images_info.append(
                draw_examples(
                    panels, p["manifest"]["crops_fixed_before_fusion"], figures / (kind + ".png")
                )
            )
            for name, image in panels.items():
                example_arrays[kind + "_" + name] = image
        if case_index % 5 == 4:
            save_json(OUT / "fusion_partial.json", {"provenance": p, "rows": records})
            print(f"fusion_cases={case_index + 1}", flush=True)
    if sum(path.stat().st_size for path in figures.glob("*.png")) >= 2_000_000:
        raise RuntimeError("total figure limit exceeded")
    save_json(
        OUT / "fusion.json",
        {
            "provenance": p,
            "baseline": diagnostics(aligned, aligned),
            "figures": images_info,
            "rows": records,
        },
    )
    np.savez_compressed(OUT / "examples.npz", **example_arrays)
    frame = pd.DataFrame(records).drop(
        columns=["forward_matrices", "correction_matrices", "control_forward_matrices"]
    )
    frame.to_csv(OUT / "fusion.csv", index=False)
    lines = [
        "# Deviation from the aligned fusion — single-sample pilot",
        "",
        "PSNR/SSIM are deviation from the aligned fusion, never quality. Means ± sample",
        "SD over five seeds; failures retained with identity fallback. Laplacian variance",
        "is a diagnostic only. Control is brought back to the original coordinate frame.",
        "",
        "| Kind | Magnitude | Arm | Deviation PSNR dB | Deviation SSIM | "
        "Laplacian variance diagnostic | Failed registrations |",
        "|---|---:|---|---:|---:|---:|---:|",
    ]
    for key, group in frame.groupby(["kind", "magnitude", "arm"], sort=True):
        lines.append(
            "| "
            + " | ".join(map(str, key))
            + " | "
            + " | ".join(
                [
                    mean_std(group.deviation_psnr_db),
                    mean_std(group.deviation_ssim),
                    mean_std(group.laplacian_variance_diagnostic),
                    str(group.failed_registrations.sum()),
                ]
            )
            + " |"
        )
    lines += [
        "",
        "Baseline Laplacian variance diagnostic: "
        + str(diagnostics(aligned, aligned)["laplacian_variance_diagnostic"])
        + ".",
        "",
        "Fixed example rule: first seed, maximum translation/rotation, "
        "all arms; no output selection.",
        "![Translation: fixed 100% input-selected crops](figures/translation.png)",
        "![Rotation: fixed 100% input-selected crops](figures/rotation.png)",
        "",
        "Every crop is 64x64 source pixels and 64x64 PNG pixels. Overviews alone are resized.",
        "Raw arrays, full transforms, runtimes, definitions and provenance: results/m8/fusion.json",
        "and examples.npz. Configuration: pilot.toml. Default cue/depth parameters unchanged.",
        "Regenerate: uv run python Evaluation/m8/fusion_pilot.py",
        "",
    ]
    (HERE / "PILOT.md").write_text("\n".join(lines), encoding="utf-8")
    print("fusion_pilot=PASS", flush=True)


if __name__ == "__main__":
    main()
