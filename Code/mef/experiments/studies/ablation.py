"""CO7 Mertens ablations (PROTOCOL.md P8): quality cues, their exponents, pyramid depth.

Scenes: Evaluation/manifests/ablation_scenes.json (20 MEFB pairs at native size, 10 SICE scenes on
their five-exposure set at 1024 px). The deduplicated grid, fixed before any output:
- cues:      each non-empty subset of (contrast, saturation, well-exposedness) with
             exponents 0/1; the full set is the default configuration;
- exponents: every (contrast, saturation, exposure) in {0.5, 1, 2}^3 except (1, 1, 1);
- depth:     total pyramid levels 1 .. each scene's default - 1 (the default is the
             full-set case above; 1 level is plain per-pixel weighted blending).
Each output is scored against its own inputs with the official MEF-SSIM, with the
standard diagnostics, plus the earlier depth observation's own measure: the share of
pixels whose mean RGB is >= 0.98 inside the highlight crop (Evaluation/m2/DEPTH.md).
"""

import itertools
import json

import numpy as np

from mef.data.manifest import load_manifest
from mef.experiments.engine import standard_task
from mef.experiments.methods import quantize
from mef.experiments.provenance import REPO
from mef.experiments.studies.common import study_crops
from mef.fusion.pyramid import default_levels

NAMES = ("contrast_weight", "saturation_weight", "exposure_weight")


def grid(shape) -> list[tuple[str, dict]]:
    out = []
    for mask in itertools.product((0, 1), repeat=3):
        if any(mask):
            label = "cues-" + "".join("cse"[i] for i in range(3) if mask[i])
            out.append((label, dict(zip(NAMES, map(float, mask), strict=True))))
    for values in itertools.product((0.5, 1.0, 2.0), repeat=3):
        if values != (1.0, 1.0, 1.0):
            label = "exp-" + "-".join(f"{v:g}" for v in values)
            out.append((label, dict(zip(NAMES, values, strict=True))))
    for levels in range(1, default_levels(shape)):
        out.append((f"depth-{levels}", {"levels": levels}))
    return out


def tasks(config: dict) -> list[dict]:
    chosen = json.loads((REPO / config["study"]["scenes_file"]).read_text(encoding="utf-8"))
    out = []
    for dataset, manifest_name in (("mefb", "mefb"), ("sice", "sice_study")):
        manifest = load_manifest(manifest_name)
        crops = study_crops(dataset)
        for scene_id in chosen[dataset]:
            scene = manifest.scene(scene_id)
            if dataset == "sice":
                indices = scene.extras["exposure_sets"]["five"]
            else:
                indices = list(range(scene.k))
            cases = [
                {
                    "id": f"{scene_id}--{label}",
                    "method": "mertens",
                    "params": params,
                    "condition": {"dataset": dataset, "setting": label},
                    "indices": indices,
                    "targets": [{"name": "own", "metric": "mef_ssim", "indices": indices}],
                }
                for label, params in grid((scene.height, scene.width))
            ]
            out.append(
                {
                    "manifest": manifest_name,
                    "scene": scene_id,
                    "crops": crops[scene_id],
                    "cases": cases,
                }
            )
    return out


def run_task(task: dict, run_dir) -> int:
    crop = task["crops"].get("highlights")

    def highlight(case, image, scene):
        if crop is None:
            return {}
        patch = quantize(image)[
            crop["y"] : crop["y"] + crop["size"], crop["x"] : crop["x"] + crop["size"]
        ]
        return {"highlight_mean_rgb_098_pct": float(np.mean(patch.mean(axis=-1) >= 0.98) * 100)}

    return standard_task(task, run_dir, extra=highlight)
