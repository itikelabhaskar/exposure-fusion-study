"""CO6 dynamic scenes on DeghostingIQA (PROTOCOL.md P6).

All 20 sequences at the database's own fused geometry (Evaluation/manifests/deghostingiqa_study.json:
MATLAB-decoded PNG inputs, five scenes reduced by MATLAB imresize). Our methods are fused
from those files; the database's own 9 published outputs per scene are scored through the
same path against the same files, so our rank among them is like for like and their
per-scene SRCC against MOS must reproduce the M4 validation. MEF-SSIMd sweeps every
exposure as reference (the official definition); the SPD-MEF fusion reference is chosen
by the authors' rule and recorded. The camera-motion audit
(Evaluation/manifests/dynamic_camera_audit.json) flagged no scene, so there is no registered arm.
"""

import json

import numpy as np

from mef.data.io import read_image
from mef.data.loader import load_stack
from mef.data.manifest import data_root, load_manifest
from mef.experiments.engine import case_record, standard_task
from mef.experiments.provenance import REPO, write_json
from mef.experiments.studies.common import method_params, study_crops
from mef.fusion.spd_mef import select_reference
from mef.metrics.diagnostics import diagnose

PUBLISHED = "published:"


def tasks(config: dict) -> list[dict]:
    study = config["study"]
    audit = json.loads((REPO / study["camera_audit"]).read_text(encoding="utf-8"))
    if audit["flagged"]:
        raise SystemExit(
            f"camera motion flagged in {audit['flagged']}: this study defines no "
            "registered arm, so it must be extended (PROTOCOL.md P6) before it can run"
        )
    manifest = load_manifest(study["manifest"])
    crops = study_crops("deghostingiqa")
    out = []
    for scene in manifest.scenes:
        everything = list(range(scene.k))
        target = [{"name": "own", "metric": "mef_ssimd", "indices": everything}]
        cases = [
            {
                "id": f"{scene.id}--{method}",
                "method": method,
                "params": method_params(config, method),
                "indices": everything,
                "targets": target,
            }
            for method in study["methods"]
        ]
        cases += [
            {"id": f"{scene.id}--pub-{name}", "method": PUBLISHED + name, "targets": target}
            for name in scene.extras["fused"]
        ]
        out.append(
            {
                "manifest": study["manifest"],
                "scene": scene.id,
                "crops": crops[scene.id],
                "cases": cases,
            }
        )
    return out


def _published(task: dict, run_dir) -> int:
    """Record the database's own outputs: no fusion, scored from the published file."""
    scene = load_manifest(task["manifest"]).scene(task["scene"])
    written = 0
    for case in task["cases"]:
        name = case["method"][len(PUBLISHED) :]
        entry = scene.extras["fused"][name]
        try:
            image = read_image(data_root() / entry["path"])  # fails for the corrupt file
            record = case_record(
                case,
                scene.id,
                status="ok",
                fused=entry["path"],
                fused_sha256=entry["sha256"],
                mos=entry.get("mos"),
                diagnostics=diagnose(image.astype(np.float64), task.get("crops")),
                jobs=[
                    {
                        "id": f"{case['id']}__own",
                        "metric": "mef_ssimd",
                        "target": "own",
                        "fused": entry["path"],
                        "inputs": [e.path for e in scene.exposures],
                    }
                ],
            )
        except Exception as error:
            record = case_record(
                case, scene.id, status="error", error=repr(error), jobs=[], mos=entry.get("mos")
            )
        write_json(run_dir / "cases" / f"{case['id']}.json", record)
        written += 1
    return written


def run_task(task: dict, run_dir) -> int:
    ours = [c for c in task["cases"] if not c["method"].startswith(PUBLISHED)]
    theirs = [c for c in task["cases"] if c["method"].startswith(PUBLISHED)]

    def reference(case, image, scene):
        if not case["method"].startswith("spd"):
            return {}
        return {"spd_reference_index": int(select_reference(load_stack(scene)))}

    written = 0
    if ours:
        written += standard_task({**task, "cases": ours}, run_dir, extra=reference)
    if theirs:
        written += _published({**task, "cases": theirs}, run_dir)
    return written
