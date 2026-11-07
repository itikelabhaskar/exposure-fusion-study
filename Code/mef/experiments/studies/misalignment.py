"""CO5 misalignment on MEFB (PROTOCOL.md P5, decision D2).

Per scene (Evaluation/manifests/misalignment_scenes.json), the darker exposure (index 0) is moved
by a seeded transform while the reference (index 1) stays fixed. Four arms:
- raw:      fuse the misaligned pair as is;
- ecc:      register exposure 0 to the reference (affine ECC, equalised luma), then fuse;
- sift:     the same with SIFT partial-affine (RANSAC, seeded);
- control:  both exposures get the same transform (no relative misalignment), the fused
            image is warped back; this measures resampling and common motion, not pure blur.
Zero magnitude: raw and control are computed once and must equal the clean fusion; the
registered arms still run registration (one per seed), so its bias is measured too.
Every fused image is scored against the clean, unperturbed pair; both are cropped by the
same 24 px margin, so warp borders never enter the score.
"""

import json
import time

import cv2
import numpy as np

from mef.align import perturb, registration
from mef.data.io import write_image
from mef.data.loader import load_stack
from mef.data.manifest import load_manifest
from mef.experiments.engine import case_record, save_fused
from mef.experiments.methods import fuse
from mef.experiments.provenance import REPO, write_json
from mef.experiments.studies.common import method_params, study_crops

ARMS = ("raw", "ecc", "sift", "control")
REGISTRATION = {"ecc": "ecc_affine", "sift": "sift"}


def conditions(config: dict) -> list[dict]:
    p = config["perturbation"]
    out = [{"kind": "none", "magnitude": 0.0, "seed": None, "arm": a} for a in ("raw", "control")]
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


def condition_id(c: dict) -> str:
    seed = "x" if c["seed"] is None else c["seed"]
    return f"{c['arm']}-{c['kind']}-{c['magnitude']:g}-s{seed}"


def tasks(config: dict) -> list[dict]:
    selection = json.loads((REPO / config["study"]["scenes_file"]).read_text(encoding="utf-8"))
    crops = study_crops("mefb")
    out = []
    for scene_id in selection["scenes"]:
        cases = [
            {
                "id": f"{scene_id}--{condition_id(c)}--{method}",
                "method": method,
                "params": method_params(config, method),
                "condition": c,
                "targets": [{"name": "clean", "metric": "mef_ssim"}],
            }
            for c in conditions(config)
            for method in config["study"]["methods"]
        ]
        out.append(
            {
                "manifest": config["study"]["manifest"],
                "scene": scene_id,
                "crops": crops[scene_id],
                "reference": selection["reference_index"],
                "margin": selection["margin_px"],
                "cases": cases,
            }
        )
    return out


def _shifted_crops(crops: dict, margin: int, shape) -> dict:
    """Crops in the cropped frame; any crop cut by the margin is left out."""
    h, w = shape
    out = {}
    for kind, c in crops.items():
        y, x, s = c["y"] - margin, c["x"] - margin, c["size"]
        if y >= 0 and x >= 0 and y + s <= h and x + s <= w:
            out[kind] = {"y": y, "x": x, "size": s}
    return out


def _support(matrix: np.ndarray, shape, margin: int) -> float:
    """Largest displacement a correction applies at the corners of the scored area."""
    h, w = shape
    corners = np.array(
        [
            [margin, margin, 1],
            [w - 1 - margin, margin, 1],
            [margin, h - 1 - margin, 1],
            [w - 1 - margin, h - 1 - margin, 1],
        ],
        np.float64,
    ).T
    moved = np.asarray(matrix, np.float64) @ corners
    return float(np.max(np.hypot(*(moved - corners[:2]))))


def run_task(task: dict, run_dir) -> int:
    scene = load_manifest(task["manifest"]).scene(task["scene"])
    clean = load_stack(scene)
    ref, margin = task["reference"], task["margin"]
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
                prepared[key] = _prepare(clean, c, ref, margin, shape)
            stack, info, post = prepared[key]
            if stack is None:
                raise RuntimeError(info["registration"]["reason"])
            begin = time.perf_counter()
            image = fuse(case["method"], stack, case.get("params"))
            seconds = time.perf_counter() - begin
            if post is not None:
                image = perturb.warp(image, post)
            image = perturb.crop(image, margin)
            fields = save_fused(run_dir, case["id"], image, crops)
            job = {
                "id": f"{case['id']}__clean",
                "metric": "mef_ssim",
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


def _prepare(clean, c, ref, margin, shape):
    """The stack a condition fuses, registration evidence, and any post-fusion warp."""
    if c["kind"] == "none":
        matrices = np.repeat(np.eye(2, 3)[None], len(clean), axis=0)
    else:
        matrices = perturb.transforms(
            clean.shape,
            magnitude=c["magnitude"],
            kind=c["kind"],
            seed=c["seed"],
            reference=ref,
            control=c["arm"] == "control",
        )
    moved = perturb.apply(clean, matrices)
    info = {"forward_matrices": matrices.tolist()}
    if c["arm"] == "raw":
        return moved, info, None
    if c["arm"] == "control":
        return moved, info, cv2.invertAffineTransform(matrices[0])
    stack = moved.copy()
    evidence = {}
    per_exposure = {}  # every moved exposure's evidence (CO5 has one, the shake study several)
    for i in range(len(clean)):
        if i == ref:
            continue
        result = registration.estimate(
            moved[ref],
            moved[i],
            method=REGISTRATION[c["arm"]],
            preprocessing="equalized",
            seed=c["seed"] or 0,
        )
        truth = cv2.invertAffineTransform(matrices[i])
        evidence = {
            "converged": result["converged"],
            "reason": result["reason"],
            "correction": np.asarray(result["matrix"]).tolist(),
            "endpoint_error_px": registration.endpoint_error(
                result["matrix"], truth, shape, margin=margin
            ),
            "support_px": _support(result["matrix"], shape, margin),
            "support_ok": _support(result["matrix"], shape, margin) <= margin,
        }
        # A failed estimate is identity: the case is still fused and scored (it is the
        # registered arm's real outcome) and flagged, never dropped.
        stack[i] = perturb.warp(moved[i], np.asarray(result["matrix"]))
        per_exposure[str(i)] = evidence
    info["registration"] = evidence
    if len(per_exposure) > 1:
        info["registration_per_exposure"] = per_exposure
    return stack, info, None
