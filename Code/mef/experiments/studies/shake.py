"""Extension: camera shake on scenes with moving objects (Project Report/analysis/shake.md).

CO5 moved a camera on static MEFB pairs; CO6 had moving objects but a still camera
(the camera-motion audit flagged no scene). This study combines the two on all 20
DeghostingIQA sequences at the dynamic study's geometry. In each scene one exposure is
fixed (the SPD-MEF reference chosen by the authors' rule from the clean stack); every
other exposure is moved by a seeded transform (`mef.align.perturb`, as in CO5). Arms:
- raw:  fuse the shaken stack as is;
- ecc:  register each moved exposure to the fixed one (affine ECC, equalised luma), fuse;
- sift: the same with SIFT partial-affine (RANSAC, seeded).
The zero condition is fused once raw (the clean fusion); the registered arms also run at
zero, which measures what registration costs when the camera did not move but objects
did. Every fused image is scored with MEF-SSIMd against the clean, unshaken inputs; both
are cropped by the same margin, so warp borders never enter the score.
"""

import time

from mef.align import perturb
from mef.data.io import write_image
from mef.data.loader import load_stack
from mef.data.manifest import load_manifest
from mef.experiments.engine import case_record, save_fused
from mef.experiments.methods import fuse
from mef.experiments.provenance import REPO, write_json
from mef.experiments.studies.common import method_params, study_crops
from mef.experiments.studies.misalignment import _prepare, _shifted_crops, condition_id
from mef.fusion.spd_mef import select_reference

ARMS = ("raw", "ecc", "sift")


def conditions(config: dict) -> list[dict]:
    p = config["perturbation"]
    out = [{"kind": "none", "magnitude": 0.0, "seed": None, "arm": "raw"}]
    for seed in p["seeds"]:
        out += [{"kind": "none", "magnitude": 0.0, "seed": seed, "arm": a} for a in ("ecc", "sift")]
        for kind, values in (("translation", p["translations"]), ("rotation", p["rotations"])):
            for magnitude in values:
                if magnitude == 0:
                    continue
                out += [
                    {"kind": kind, "magnitude": float(magnitude), "seed": seed, "arm": a}
                    for a in ARMS
                ]
    return out


def tasks(config: dict) -> list[dict]:
    study = config["study"]
    manifest = load_manifest(study["manifest"])
    crops = study_crops("deghostingiqa")
    out = []
    for scene in manifest.scenes:
        cases = [
            {
                "id": f"{scene.id}--{condition_id(c)}--{method}",
                "method": method,
                "params": method_params(config, method),
                "condition": c,
                "targets": [{"name": "clean", "metric": "mef_ssimd"}],
            }
            for c in conditions(config)
            for method in study["methods"]
        ]
        out.append(
            {
                "manifest": study["manifest"],
                "scene": scene.id,
                "crops": crops[scene.id],
                "margin": study["margin_px"],
                "cases": cases,
            }
        )
    return out


def run_task(task: dict, run_dir) -> int:
    scene = load_manifest(task["manifest"]).scene(task["scene"])
    clean = load_stack(scene)
    margin = task["margin"]
    fixed = int(select_reference(clean))
    shape = clean.shape[1:3]
    inputs = []
    for i, image in enumerate(perturb.crop(clean, margin)):  # the scoring target, once
        path = run_dir / "inputs" / scene.id / f"{i}.png"
        if not path.exists():
            write_image(path, image)
        inputs.append(path.relative_to(REPO).as_posix())
    crops = _shifted_crops(task["crops"], margin, (shape[0] - 2 * margin, shape[1] - 2 * margin))
    prepared: dict[str, tuple] = {}
    written = 0
    for case in task["cases"]:
        c = case["condition"]
        key = condition_id(c)
        try:
            if key not in prepared:
                prepared[key] = _prepare(clean, c, fixed, margin, shape)
            stack, info, _ = prepared[key]
            begin = time.perf_counter()
            image = fuse(case["method"], stack, case.get("params"))
            seconds = time.perf_counter() - begin
            extra = {"fixed_index": fixed}
            if case["method"].startswith("spd"):
                extra["spd_reference_index"] = int(select_reference(stack))
            image = perturb.crop(image, margin)
            fields = save_fused(run_dir, case["id"], image, crops)
            job = {
                "id": f"{case['id']}__clean",
                "metric": "mef_ssimd",
                "target": "clean",
                "fused": fields["fused"],
                "inputs": inputs,
            }
            record = case_record(
                case,
                scene.id,
                status="ok",
                single_call_seconds=seconds,
                jobs=[job],
                **fields,
                **info,
                **extra,
            )
        except Exception as error:
            record = case_record(
                case,
                scene.id,
                status="error",
                error=repr(error),
                jobs=[],
                **(prepared.get(key, (None, {}, None))[1]),
            )
        write_json(run_dir / "cases" / f"{case['id']}.json", record)
        written += 1
    return written
