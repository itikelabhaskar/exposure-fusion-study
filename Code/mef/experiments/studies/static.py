"""CO3 static comparison on MEFB (PROTOCOL.md P4): every pair, native size, own inputs.

Each case fuses one pair with one method; its single metric job scores the fused image
against that pair's original input files with the official MEF-SSIM.
"""

from mef.data.manifest import load_manifest
from mef.experiments.engine import standard_task
from mef.experiments.studies.common import method_params, study_crops


def tasks(config: dict) -> list[dict]:
    study = config["study"]
    manifest = load_manifest(study["manifest"])
    crops = study_crops("mefb")
    out = []
    for scene in manifest.scenes:
        everything = list(range(scene.k))
        cases = [
            {
                "id": f"{scene.id}--{method}",
                "method": method,
                "params": method_params(config, method),
                "indices": everything,
                "targets": [{"name": "own", "metric": "mef_ssim", "indices": everything}],
            }
            for method in study["methods"]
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


def run_task(task: dict, run_dir) -> int:
    return standard_task(task, run_dir)
