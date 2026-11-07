"""Input-only check for camera motion in the dynamic sequences (PROTOCOL.md P6).

    uv run python scripts/audit_camera_motion.py

Writes Evaluation/manifests/dynamic_camera_audit.json.

DeghostingIQA's paper describes aligned (tripod) sequences, so object motion is the
variable under study. A scene is flagged for camera motion only if, for some exposure,
equalised ECC (affine) and equalised SIFT (partial affine, RANSAC) registered against the
SPD-MEF reference exposure both converge, agree within 1 px, and both move the 5x5
interior grid by more than 1.5 px on average (study geometry). Agreement between two
different estimators guards against moving objects pulling one of them. A flagged scene
gets a separately reported registered arm; an unflagged one is fused as captured.
"""

import json
from pathlib import Path

import numpy as np

from mef.align.registration import endpoint_error, estimate
from mef.data.loader import load_stack
from mef.data.manifest import load_manifest
from mef.fusion.spd_mef import select_reference

ROOT = Path(__file__).resolve().parents[1]
AGREE_PX, MOTION_PX, MARGIN = 1.0, 1.5, 24


def audit(scene) -> dict:
    stack = load_stack(scene)
    ref = int(select_reference(stack))
    shape = stack.shape[1:3]
    rows, flagged = [], False
    for i in range(len(stack)):
        if i == ref:
            continue
        ecc = estimate(stack[ref], stack[i], method="ecc_affine", preprocessing="equalized")
        sift = estimate(stack[ref], stack[i], method="sift", preprocessing="equalized", seed=1701)
        row = {
            "exposure": i,
            "ecc_converged": ecc["converged"],
            "sift_converged": sift["converged"],
        }
        if ecc["converged"] and sift["converged"]:
            identity = np.eye(2, 3)
            row.update(
                ecc_px=endpoint_error(ecc["matrix"], identity, shape, margin=MARGIN),
                sift_px=endpoint_error(sift["matrix"], identity, shape, margin=MARGIN),
                agreement_px=endpoint_error(ecc["matrix"], sift["matrix"], shape, margin=MARGIN),
            )
            row["camera_motion"] = (
                row["agreement_px"] <= AGREE_PX and min(row["ecc_px"], row["sift_px"]) > MOTION_PX
            )
            flagged |= row["camera_motion"]
        rows.append(row)
    return {"id": scene.id, "reference": ref, "camera_motion": flagged, "exposures": rows}


def main() -> None:
    scenes = [audit(s) for s in load_manifest("deghostingiqa_study").scenes]
    data = {
        "schema": 1,
        "rule": __doc__.split("\n\n", 4)[3].strip(),
        "flagged": [s["id"] for s in scenes if s["camera_motion"]],
        "scenes": scenes,
    }
    out = ROOT / "Evaluation/manifests" / "dynamic_camera_audit.json"
    out.write_text(json.dumps(data, indent=1, default=float) + "\n", encoding="utf-8")
    print(f"camera motion flagged in {len(data['flagged'])} of {len(scenes)}: {data['flagged']}")


if __name__ == "__main__":
    main()
