"""Regenerate one-sample registration and fusion pilots without quality claims."""

import argparse
import hashlib
import json
import sys
import tomllib
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Evaluation/m2"))
from compare_reference import load_sample, provenance, sample_manifest  # noqa: E402

from mef.align import perturb, registration  # noqa: E402

HERE = ROOT / "Evaluation/m8"
OUT = ROOT / "results/m8"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs(config_path):
    cv2.setNumThreads(1)
    config = tomllib.loads(config_path.read_text(encoding="utf-8"))
    if len(config["seeds"]) < 5 or len(set(config["seeds"])) != len(config["seeds"]):
        raise ValueError("at least five distinct seeds required")
    stack, records = load_sample()
    manifest = sample_manifest(stack, records)
    radius = np.hypot(*[(n - 1) / 2 for n in stack.shape[1:3]])
    required = (
        max(config["translations"])
        + 2 * radius * np.sin(np.deg2rad(max(config["rotations"])) / 2)
        + 4
    )
    if config["margin"] < required:
        raise ValueError("margin insufficient for configured perturbations and interpolation")
    p = provenance(manifest)
    p["config"] = config
    p["config_sha256"] = digest(config_path)
    sources = list((ROOT / "Code/mef/align").glob("*.py")) + list(HERE.glob("*.py"))
    p["source_sha256"].update({s.relative_to(ROOT).as_posix(): digest(s) for s in sources})
    OUT.mkdir(parents=True, exist_ok=True)
    return stack, config, p


def cases(config):
    for kind, magnitudes in [
        ("translation", config["translations"]),
        ("rotation", config["rotations"]),
    ]:
        for magnitude in magnitudes:
            for seed in config["seeds"]:
                yield kind, magnitude, seed


def transform_case(stack, config, kind, magnitude, seed, *, control=False):
    matrices = perturb.transforms(
        stack.shape,
        magnitude=magnitude,
        kind=kind,
        seed=seed,
        reference=config["reference_index"],
        control=control,
    )
    return perturb.apply(stack, matrices), matrices


def native(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def save_json(path, value):
    path.write_text(
        json.dumps(value, indent=2, default=native, allow_nan=False) + "\n", encoding="utf-8"
    )


def registration_run(config_path):
    stack, config, p = inputs(config_path)
    reference = config["reference_index"]
    rows = []
    for case_index, (kind, magnitude, seed) in enumerate(cases(config)):
        moving, ground = transform_case(stack, config, kind, magnitude, seed)
        for method in registration.METHODS:
            for prep in registration.PREPROCESSINGS:
                for exposure in range(len(stack)):
                    if exposure == reference:
                        continue
                    start = perf_counter()
                    result = registration.estimate(
                        stack[reference],
                        moving[exposure],
                        method=method,
                        preprocessing=prep,
                        seed=seed,
                    )
                    elapsed = perf_counter() - start
                    truth = cv2.invertAffineTransform(ground[exposure])
                    error = registration.endpoint_error(
                        result["matrix"], truth, stack.shape[1:], margin=config["margin"]
                    )
                    rows.append(
                        {
                            "kind": kind,
                            "magnitude": magnitude,
                            "seed": seed,
                            "exposure": exposure,
                            "endpoint_error": error,
                            "runtime_seconds": elapsed,
                            "ground_truth_forward": ground[exposure],
                            "expected_correction": truth,
                            **result,
                        }
                    )
        if case_index % 5 == 4:
            save_json(OUT / "registration_partial.json", {"provenance": p, "rows": rows})
            print(f"registration_cases={case_index + 1}", flush=True)
    save_json(OUT / "registration.json", {"provenance": p, "rows": rows})
    frame = pd.DataFrame(rows)
    simple = frame.drop(columns=["matrix", "ground_truth_forward", "expected_correction"])
    simple.to_csv(OUT / "registration.csv", index=False)
    selection = []
    for (method, prep), group in frame.groupby(["method", "preprocessing"], sort=True):
        ok = group[group.converged]
        selection.append(
            {
                "method": method,
                "preprocessing": prep,
                "attempts": len(group),
                "failures": int((~group.converged).sum()),
                "mean_all_endpoint_error": float(group.endpoint_error.mean()),
                "mean_success_endpoint_error": None
                if ok.empty
                else float(ok.endpoint_error.mean()),
            }
        )
    chosen = {}
    for method in registration.METHODS:
        candidates = [r for r in selection if r["method"] == method]
        best = min(
            candidates,
            key=lambda r: (
                r["mean_all_endpoint_error"],
                r["failures"],
                r["preprocessing"] != "gradient",
            ),
        )
        chosen[method] = best["preprocessing"]
    choice = {
        "config_sha256": p["config_sha256"],
        "source_sha256": p["source_sha256"],
        "selection_rule": "lowest all-attempt mean EPE; identity on failure; then failures",
        "chosen": chosen,
        "alternatives": selection,
    }
    save_json(OUT / "preprocessing_choice.json", choice)
    lines = [
        "# Registration endpoint error — single-sample pilot",
        "",
        "All attempts count; failures use identity. Error in pixels. Successful-only",
        "means remain separate. No fusion-quality conclusion follows from these errors.",
        "",
        "| Method | Preprocessing | Attempts | Failures | Mean all EPE | Mean success EPE |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for r in selection:
        success = (
            "NA"
            if r["mean_success_endpoint_error"] is None
            else f"{r['mean_success_endpoint_error']:.4f}"
        )
        lines.append(
            f"| {r['method']} | {r['preprocessing']} | {r['attempts']} | "
            f"{r['failures']} | {r['mean_all_endpoint_error']:.4f} | {success} |"
        )
    lines += [
        "",
        "Per magnitude: first average the three non-reference exposures within each",
        "seed, then mean ± sample SD over five seeds (ddof=1). All failures retained.",
        "",
        "| Kind | Magnitude | Method | Preprocessing | EPE mean ± SD | Failed / attempted |",
        "|---|---:|---|---|---:|---:|",
    ]
    for key, group in frame.groupby(["kind", "magnitude", "method", "preprocessing"], sort=True):
        values = group.groupby("seed").endpoint_error.mean()
        lines.append(
            "| "
            + " | ".join(map(str, key))
            + f" | {values.mean():.4f} ± {values.std(ddof=1):.4f} | "
            f"{int((~group.converged).sum())} / {len(group)} |"
        )
    lines += [
        "",
        "Selected before fusion: " + json.dumps(chosen) + ".",
        "Zero-magnitude results include any intrinsic sample alignment discrepancy.",
        "Full per-exposure matrices, statuses, inliers/correlation, runtime, source hashes",
        "and environment provenance: results/m8/registration.json.",
        "Regenerate: uv run python Evaluation/m8/pilot.py registration",
        "",
    ]
    (HERE / "REGISTRATION.md").write_text("\n".join(lines), encoding="utf-8")
    print("registration=PASS", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["registration"])
    parser.add_argument("--config", type=Path, default=HERE / "pilot.toml")
    args = parser.parse_args()
    registration_run(args.config)


if __name__ == "__main__":
    main()
