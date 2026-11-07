"""Build the exact input files each study fuses and scores (PROTOCOL.md D4, D6).

    uv run python scripts/prepare_study_inputs.py mefb-check      # decoder agreement only
    uv run python scripts/prepare_study_inputs.py deghostingiqa sice

- mefb-check: decodes all 200 MEFB inputs with MATLAB's imread and compares them with
  our OpenCV decode, pixel for pixel. If every image agrees, MEFB studies read the
  original files directly (the official metric's own path), with no derived copies.
- deghostingiqa: MATLAB decodes every input sequence and, for the five scenes whose
  published fused images are smaller, resizes it to that size with imresize's default
  (the path validated in M4). Writes data/study/deghostingiqa/ and the derived manifest
  Evaluation/manifests/deghostingiqa_study.json.
- sice: decodes the exposures a study needs (the five-set plus the close triple) and
  the reference, capped at a 1024 px long side (mef.data.resize), one at a time. Writes
  data/study/sice/ and Evaluation/manifests/sice_study.json.

Derived manifests use the normal schema, so the loader verifies every derived file by
sha256; each entry also records the original file it came from.
"""

import argparse
import copy
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

from mef.data.io import read_image, sha256_file, write_image
from mef.data.loader import load_file, load_stack
from mef.data.manifest import data_root, load_manifest
from mef.data.resize import apply_policy
from mef.metrics.bridge import find_runtime

ROOT = Path(__file__).resolve().parents[1]
SICE_CAP = 1024


def matlab_export(rows: list[tuple[Path, Path, int, int]]) -> None:
    """Run matlab/export_decoded.m on (src, dst, height, width) rows."""
    with tempfile.TemporaryDirectory() as tmp:
        jobs = Path(tmp) / "jobs.csv"
        with jobs.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["src", "dst", "height", "width"])
            for src, dst, h, w in rows:
                writer.writerow([Path(src).as_posix(), Path(dst).as_posix(), h, w])
        runtime = find_runtime("matlab")
        matlab_dir = (ROOT / "matlab").as_posix()
        statement = f"addpath('{matlab_dir}'); export_decoded('{jobs.as_posix()}');"
        subprocess.run(runtime.command(statement), check=True, capture_output=True)
        if not Path(f"{jobs}.done").exists():
            raise RuntimeError("MATLAB export did not finish")


def canonical_png(path: Path) -> None:
    """Re-encode a PNG losslessly without metadata, so equal pixels give equal bytes.

    MATLAB's imwrite stamps a tIME chunk (the write time) into every PNG, which would
    change the file hash on every run although the pixels are identical.
    """
    image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise OSError(f"cannot re-encode {path}")
    encoded.tofile(str(path))


def mefb_check() -> None:
    manifest = load_manifest("mefb")
    root = data_root()
    with tempfile.TemporaryDirectory() as tmp:
        rows, pairs = [], []
        for scene in manifest.scenes:
            for i, entry in enumerate(scene.exposures):
                dst = Path(tmp) / f"{scene.id}_{i}.png"
                rows.append((root / entry.path, dst, 0, 0))
                pairs.append((entry, dst))
        matlab_export(rows)
        differ = []
        for entry, dst in pairs:
            ours = np.rint(load_file(entry) * 255).astype(np.uint8)
            theirs = np.rint(read_image(dst) * 255).astype(np.uint8)
            if ours.shape != theirs.shape or not np.array_equal(ours, theirs):
                differ.append(entry.path)
    print(f"mefb decode agreement: {len(pairs) - len(differ)}/{len(pairs)} identical")
    for path in differ:
        print(f"  differs: {path}")
    if differ:
        raise SystemExit(1)


def derived_entry(path: Path, original, extra: dict | None = None) -> dict:
    return {
        "path": path.relative_to(data_root()).as_posix(),
        "sha256": sha256_file(path),
        "source_path": original.path,
        "source_sha256": original.sha256,
        **(extra or {}),
    }


def write_manifest(raw: dict, name: str) -> None:
    out = ROOT / "Evaluation/manifests" / f"{name}.json"
    out.write_text(json.dumps(raw, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} ({len(raw['scenes'])} scenes)")


def deghostingiqa() -> None:
    manifest = load_manifest("deghostingiqa")
    root = data_root()
    out_dir = root / "data" / "study" / "deghostingiqa"
    rows, scenes = [], []
    for scene in manifest.scenes:
        size = scene.extras["fused_size"]
        h, w = size["height"], size["width"]
        resize = (h, w) != (scene.height, scene.width)
        files = []
        for i, entry in enumerate(scene.exposures):
            dst = out_dir / scene.id / f"{i}.png"
            rows.append((root / entry.path, dst, h if resize else 0, w if resize else 0))
            files.append((dst, entry))
        scenes.append((scene, h, w, resize, files))
    matlab_export(rows)
    for _, dst, _, _ in rows:
        canonical_png(dst)
    raw = {
        "schema": 1,
        "dataset": "DeghostingIQA (study inputs)",
        "source": {
            "derived_from": "Evaluation/manifests/deghostingiqa.json",
            "decoder": "MATLAB imread",
            "resize": "MATLAB imresize default (bicubic, antialiased) to the published fused "
            "size, only where it differs from the input size",
        },
        "notes": ["Pixels here are exactly what fusion reads and the official metric scores."],
        "scenes": [],
    }
    for scene, h, w, resize, files in scenes:
        extras = copy.deepcopy(scene.extras)
        extras.pop("crops", None)  # native-geometry crops; study crops are in study_crops.json
        extras["resized_from"] = [scene.height, scene.width] if resize else None
        raw["scenes"].append(
            {
                "id": scene.id,
                "width": w,
                "height": h,
                "exposures": [derived_entry(dst, entry, entry.meta) for dst, entry in files],
                "extras": extras,
            }
        )
    write_manifest(raw, "deghostingiqa_study")


def sice() -> None:
    manifest = load_manifest("sice_subset")
    out_dir = data_root() / "data" / "study" / "sice"
    raw = {
        "schema": 1,
        "dataset": "SICE subset (study inputs)",
        "source": {
            "derived_from": "Evaluation/manifests/sice_subset.json",
            "decoder": "OpenCV imread",
            "resize": f"long side capped at {SICE_CAP} px, INTER_AREA (mef.data.resize)",
        },
        "notes": [
            "Only the exposures used by the study (five-set and close triple) are kept; "
            "exposure_sets are re-indexed into this list, in luminance order.",
        ],
        "scenes": [],
    }
    for scene in manifest.scenes:
        sets = scene.extras["exposure_sets"]
        needed = sorted(set(sets["five"]) | set(sets["close"]))
        stack = load_stack(scene, indices=needed, max_side=SICE_CAP)
        exposures = []
        for slot, index in enumerate(needed):
            dst = out_dir / scene.id / f"{index}.png"
            write_image(dst, stack[slot])
            exposures.append(derived_entry(dst, scene.exposures[index], {"bracket_index": index}))
        ref = scene.extras["reference"]
        ref_entry = type(scene.exposures[0])(ref["path"], ref["sha256"])
        ref_image = apply_policy(load_file(ref_entry), SICE_CAP)
        ref_dst = out_dir / scene.id / "reference.png"
        write_image(ref_dst, ref_image)
        extras = {
            "part": scene.extras["part"],
            "bracket_k": scene.k,
            "native_size": [scene.height, scene.width],
            "exposure_sets": {k: [needed.index(i) for i in v] for k, v in sets.items()},
            "reference": derived_entry(ref_dst, ref_entry),
            "crops_fractional": scene.extras["crops_fractional"],
        }
        h, w = stack.shape[1:3]
        raw["scenes"].append(
            {"id": scene.id, "width": w, "height": h, "exposures": exposures, "extras": extras}
        )
        print(f"  {scene.id}: {len(needed)} exposures -> {h}x{w}", flush=True)
    write_manifest(raw, "sice_study")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("steps", nargs="+", choices=["mefb-check", "deghostingiqa", "sice"])
    args = parser.parse_args()
    for step in args.steps:
        {"mefb-check": mefb_check, "deghostingiqa": deghostingiqa, "sice": sice}[step]()


if __name__ == "__main__":
    sys.exit(main())
