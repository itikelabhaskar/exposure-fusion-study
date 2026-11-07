"""Fix every study's evaluation crops from the inputs alone, before any fused output.

    uv run python scripts/select_study_crops.py          # writes Evaluation/manifests/study_crops.json
    uv run python scripts/select_study_crops.py --render  # also draws results/crops/*.png

Crops are in each study's own pixel geometry (PROTOCOL.md D4):
- MEFB (native): the data owner's highlights/shadows/texture from Evaluation/manifests/mefb.json,
  plus an edge (seam/halo) crop.
- DeghostingIQA (published fused size): highlights/shadows/texture recomputed at that
  size with the same function, an edge crop, and a moving-boundary crop against the
  reference exposure that SPD-MEF's own rule selects.
- SICE (1024 px cap): the owner's fractional crops converted to pixels, plus an edge
  crop, all on the five-exposure set.
"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from mef.data.crops import select_crops, select_edge_crop, select_motion_crop
from mef.data.io import write_image
from mef.data.loader import load_stack
from mef.data.manifest import load_manifest
from mef.fusion.spd_mef import select_reference

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Evaluation/manifests" / "study_crops.json"
COLOURS = {
    "highlights": (1, 0.2, 0.2),
    "shadows": (0.2, 0.4, 1),
    "texture": (0.2, 0.9, 0.2),
    "edges": (1, 0.9, 0.1),
    "motion": (1, 0.2, 1),
}


def mefb():
    out = {}
    for scene in load_manifest("mefb").scenes:
        stack = load_stack(scene)
        out[scene.id] = {**scene.extras["crops"], "edges": select_edge_crop(stack)}
    return out


def deghostingiqa():
    out = {}
    for scene in load_manifest("deghostingiqa_study").scenes:
        stack = load_stack(scene)
        reference = int(select_reference(stack))
        crops = select_crops(stack)
        crops["edges"] = select_edge_crop(stack)
        crops["motion"] = {**select_motion_crop(stack, reference), "reference": reference}
        out[scene.id] = crops
    return out


def sice():
    out = {}
    for scene in load_manifest("sice_study").scenes:
        stack = load_stack(scene, indices=scene.extras["exposure_sets"]["five"])
        h, w = stack.shape[1:3]
        crops = {}
        for kind, frac in scene.extras["crops_fractional"].items():
            size = int(round(min(frac["h"] * h, frac["w"] * w)))
            y = min(int(round(frac["y"] * h)), h - size)
            x = min(int(round(frac["x"] * w)), w - size)
            crops[kind] = {"y": y, "x": x, "size": size, "informative": frac["informative"]}
        crops["edges"] = select_edge_crop(stack)
        out[scene.id] = crops
    return out


def render(dataset: str, manifest: str, crops: dict) -> None:
    """One sheet per scene: middle exposure with boxes, then each crop at 1:1."""
    folder = ROOT / "results" / "crops" / dataset
    for scene in load_manifest(manifest).scenes:
        stack = load_stack(scene)
        mid = stack[(scene.k - 1) // 2].copy()
        tiles = []
        for kind, c in crops[scene.id].items():
            y, x, s = c["y"], c["x"], c["size"]
            cv2.rectangle(mid, (x, y), (x + s - 1, y + s - 1), COLOURS[kind], 3)
            source = stack[c.get("reference", (scene.k - 1) // 2)]
            tile = np.zeros((128, 128 * scene.k + 8, 3), np.float32)
            for i in range(scene.k):  # every exposure, so motion and clipping are visible
                patch = stack[i, y : y + s, x : x + s]
                patch = cv2.resize(patch, (128, 128), interpolation=cv2.INTER_NEAREST)
                tile[:, i * 128 : (i + 1) * 128] = patch
            tile[:, -8:] = COLOURS[kind]
            del source
            tiles.append(tile)
        width = max(t.shape[1] for t in tiles)
        scale = width / mid.shape[1]
        overview = cv2.resize(mid, (width, int(round(mid.shape[0] * scale))))
        rows = [overview] + [np.pad(t, ((4, 0), (0, width - t.shape[1]), (0, 0))) for t in tiles]
        write_image(folder / f"{scene.id}.png", np.vstack(rows))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args()
    data = {
        "schema": 1,
        "definition": (
            "Input-only (mef.data.crops). Edge = largest large-scale luma boundary of the "
            "middle exposure; motion = largest histogram-matched disagreement with the "
            "SPD-MEF reference exposure, well-exposed pixels only. Coordinates are in "
            "each study's own pixel geometry (PROTOCOL.md D4)."
        ),
        "mefb": mefb(),
        "deghostingiqa": deghostingiqa(),
        "sice": sice(),
    }
    OUT.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    if args.render:
        for dataset, manifest in (
            ("mefb", "mefb"),
            ("deghostingiqa", "deghostingiqa_study"),
            ("sice", "sice_study"),
        ):
            render(dataset, manifest, data[dataset])
        print("rendered results/crops/")


if __name__ == "__main__":
    main()
