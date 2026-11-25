"""Measure all supported depths on the frozen author sample; no quality ranking.

Run: uv run python Evaluation/m2/depth_diagnostics.py
Primary intensity is arithmetic mean RGB after display clipping, matching the
input-only crop-selection intensity. Raw statistics are retained separately.
"""

import json
from time import perf_counter

import cv2
import numpy as np
from compare_reference import OUTPUT, ROOT, load_sample, provenance, sample_manifest

from mef.fusion.mertens import fuse
from mef.fusion.pyramid import default_levels


def brightness(image: np.ndarray) -> dict:
    """Population moments and inclusive >=0.98 share of arithmetic RGB mean."""
    intensity = np.mean(image.astype(np.float64), axis=-1)
    return {
        "mean": float(np.mean(intensity, dtype=np.float64)),
        "std": float(np.std(intensity, dtype=np.float64, ddof=0)),
        "near_white_fraction": float(np.mean(intensity >= 0.98)),
    }


def measure(stack: np.ndarray, crops: dict) -> list[dict]:
    maximum = (min(stack.shape[1:3]) - 1).bit_length() + 1
    rows = []
    for level in range(1, maximum + 1):
        begin = perf_counter()
        raw = fuse(stack, levels=level, clip=False)
        elapsed = perf_counter() - begin
        views = {}
        for label, image in [("display", np.clip(raw, 0, 1)), ("raw", raw)]:
            regions = {"whole": brightness(image)}
            for name, crop in crops.items():
                x, y, w, h = (crop[key] for key in ("x", "y", "width", "height"))
                regions[name] = brightness(image[y : y + h, x : x + w])
            views[label] = regions
        rows.append({"total_levels": level, "fusion_seconds": elapsed, **views})
    return rows


def markdown(result: dict) -> str:
    names = ["highlight", "shadow", "texture", "static_boundary"]
    lines = [
        "# Fixed-crop depth diagnostics",
        "",
        "One author sample; four frozen 64x64 crops. Each crop cell is mean / population",
        "SD / near-white percent (mean RGB >=0.98), after channel-wise display clipping.",
        "Whole mean is the same mean-RGB intensity. No metric here ranks image quality.",
        "",
        "| Total levels | Highlight | Shadow | Texture | Static edge | Whole mean |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for row in result["rows"]:
        cells = []
        for name in names:
            cell = row["display"][name]
            cells.append(
                f"{cell['mean']:.4f} / {cell['std']:.4f} / {100 * cell['near_white_fraction']:.2f}%"
            )
        lines.append(
            f"| {row['total_levels']} | "
            + " | ".join(cells)
            + f" | {row['display']['whole']['mean']:.4f} |"
        )
    p = result["provenance"]
    lines += [
        "",
        "Default: eight levels; maximum: ten (smaller dimension reaches one pixel).",
        "Raw/unclipped counterparts, per-depth runtime and complete provenance:",
        "results/m2/depth_diagnostics.json (ignored).",
        f"Execution commit: {p['git_commit']}; dirty: {p['worktree_dirty']};",
        f"UTC: {p['created_utc']}; source SHA-256:",
        p["source_sha256"]["Evaluation/m2/depth_diagnostics.py"] + ".",
        "Regenerate: uv run python Evaluation/m2/depth_diagnostics.py",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    cv2.setNumThreads(1)
    stack, records = load_sample()
    manifest = sample_manifest(stack, records)
    result = {
        "provenance": provenance(manifest),
        "definitions": {
            "intensity": "arithmetic mean RGB; no gamma linearisation",
            "primary": "float32 RGB clipped channel-wise to [0,1] before statistics",
            "alternative": "raw unclipped reconstruction; same definitions",
            "near_white": "intensity >= 0.98 (inclusive)",
            "std_ddof": 0,
            "depth": "all supported total levels through one-pixel smaller dimension",
            "default_total_levels": default_levels(stack.shape[1:3]),
            "method": "unchanged fuse defaults except explicit depth and clip=False",
        },
        "rows": measure(stack, manifest["crops_fixed_before_fusion"]),
    }
    (OUTPUT / "depth_diagnostics.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    (ROOT / "Evaluation/m2/DEPTH.md").write_text(markdown(result), encoding="utf-8")
    print("depth_diagnostics=PASS")


if __name__ == "__main__":
    main()
