"""CO4 exposure count and selection on 30 SICE scenes (PROTOCOL.md P7, decision D3).

Selections are rank positions within each scene's five-exposure set [a, b, c, d, e]
(darkest to brightest; checked against the data owner's subset in tasks()):
two = [a, e], three = [a, c, e], five; at three exposures: close (the owner's adjacent
triple around the middle of the full bracket), dark = [a, b, c], bright = [c, d, e].
Rank adjacency is a spacing proxy, not a measured exposure-value step.

Every output gets two official MEF-SSIM scores: against the common five-exposure set
(the same target for every count, so counts are comparable) and against its own inputs
(labelled; not comparable across counts). PSNR and luma SSIM against the SICE reference
(mef.metrics.reference) are reported separately: SICE references were chosen from 13
methods' outputs, including Mertens and SPD-MEF.
"""

from mef.data.io import read_image
from mef.data.manifest import data_root, load_manifest
from mef.experiments.engine import standard_task
from mef.experiments.methods import quantize
from mef.experiments.studies.common import method_params, study_crops
from mef.metrics.reference import Reference, psnr, ssim


def selections(sets: dict) -> dict[str, list[int]]:
    a, b, c, d, e = sets["five"]
    chosen = {
        "two": [a, e],
        "three": [a, c, e],
        "five": [a, b, c, d, e],
        "close": list(sets["close"]),
        "dark": [a, b, c],
        "bright": [c, d, e],
    }
    if sets["two"] != chosen["two"] or sets["three"] != chosen["three"]:
        raise ValueError("owner's nested sets differ from the declared rank definitions")
    return chosen


def tasks(config: dict) -> list[dict]:
    study = config["study"]
    manifest = load_manifest(study["manifest"])
    crops = study_crops("sice")
    out = []
    for scene in manifest.scenes:
        sets = selections(scene.extras["exposure_sets"])
        five = sets["five"]
        cases = []
        for name, indices in sets.items():
            targets = [{"name": "common", "metric": "mef_ssim", "indices": five}]
            if indices != five:
                targets.append({"name": "own", "metric": "mef_ssim", "indices": indices})
            for method in study["methods"]:
                cases.append(
                    {
                        "id": f"{scene.id}--{name}--{method}",
                        "method": method,
                        "params": method_params(config, method),
                        "condition": {"selection": name},
                        "indices": indices,
                        "targets": targets,
                    }
                )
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
    cache = {}

    def against_reference(case, image, scene):
        if "ref" not in cache:
            entry = scene.extras["reference"]
            cache["ref"] = Reference(
                read_image(data_root() / entry["path"]), f"SICE {scene.id} reference"
            )
        scored = quantize(image)
        return {
            "reference_psnr": psnr(scored, cache["ref"]),
            "reference_ssim": ssim(scored, cache["ref"]),
        }

    return standard_task(task, run_dir, extra=against_reference)
