"""Choose the misalignment study's scenes from the inputs alone (PROTOCOL.md P5).

    uv run python scripts/select_misalignment_scenes.py

Writes Evaluation/manifests/misalignment_scenes.json.

A MEFB pair is eligible when its clean exposures are already aligned, so that every
misalignment in the study is the one we inject:
- equalised ECC (affine) and equalised SIFT (partial affine) both converge when the
  darker exposure is registered to the brighter (the study's reference, index 1);
- their two estimates agree within 0.5 px (endpoint error on the 5x5 interior grid);
- the ECC estimate moves the grid by at most 0.5 px on average (intrinsic misalignment);
- the shorter side is at least 2 x 24 + 128 px (scoring margin plus one crop).
Fifteen scenes are drawn from the eligible pairs with seed 1701, then three ordered
reserves. A reserve replaces a scene only if that scene's input data are invalid, never
because a method or a registration fails during the study.
"""

import json
from pathlib import Path

import numpy as np

from mef.align.registration import endpoint_error, estimate
from mef.data.loader import load_stack
from mef.data.manifest import load_manifest

ROOT = Path(__file__).resolve().parents[1]
SEED, COUNT, RESERVES, MARGIN = 1701, 15, 3, 24
AGREE_PX, INTRINSIC_PX, MIN_SIDE = 0.5, 0.5, 2 * 24 + 128


def check(scene) -> dict:
    stack = load_stack(scene)
    identity = np.eye(2, 3)
    row = {"id": scene.id, "height": scene.height, "width": scene.width}
    if min(scene.height, scene.width) < MIN_SIDE:
        return {**row, "eligible": False, "reason": "too small"}
    ecc = estimate(stack[1], stack[0], method="ecc_affine", preprocessing="equalized")
    sift = estimate(stack[1], stack[0], method="sift", preprocessing="equalized", seed=SEED)
    row.update(ecc_converged=ecc["converged"], sift_converged=sift["converged"])
    if not (ecc["converged"] and sift["converged"]):
        return {**row, "eligible": False, "reason": "registration did not converge"}
    shape = stack.shape[1:3]
    agreement = endpoint_error(ecc["matrix"], sift["matrix"], shape, margin=MARGIN)
    intrinsic = endpoint_error(ecc["matrix"], identity, shape, margin=MARGIN)
    row.update(ecc_sift_agreement_px=agreement, intrinsic_px=intrinsic)
    if agreement > AGREE_PX:
        return {**row, "eligible": False, "reason": "ECC and SIFT disagree"}
    if intrinsic > INTRINSIC_PX:
        return {**row, "eligible": False, "reason": "intrinsic misalignment"}
    return {**row, "eligible": True, "reason": ""}


def main() -> None:
    scenes = sorted(load_manifest("mefb").scenes, key=lambda s: s.id)
    rows = [check(scene) for scene in scenes]
    eligible = [r["id"] for r in rows if r["eligible"]]
    order = np.random.default_rng(SEED).permutation(len(eligible))
    drawn = [eligible[i] for i in order[: COUNT + RESERVES]]
    data = {
        "schema": 1,
        "rule": __doc__.split("\n\n", 4)[3].strip(),
        "seed": SEED,
        "reference_index": 1,
        "margin_px": MARGIN,
        "eligible_count": len(eligible),
        "scenes": drawn[:COUNT],
        "reserves": drawn[COUNT:],
        "evidence": rows,
    }
    out = ROOT / "Evaluation/manifests" / "misalignment_scenes.json"
    out.write_text(json.dumps(data, indent=1, default=float) + "\n", encoding="utf-8")
    print(f"{len(eligible)} of {len(rows)} pairs eligible; chose {COUNT} + {RESERVES} reserves")


if __name__ == "__main__":
    main()
