"""Build and run MATLAB explorer jobs: fused outputs, intermediate maps and scores.

    uv run python scripts/explore.py jobs  explorer           # write the job file only
    uv run python scripts/explore.py run   explorer --workers 3
    uv run python scripts/explore.py run   sweep-quick --workers 3

Every fusion here runs the authors' MATLAB code (matlab/explore_batch.m: mertens_steps,
which equals exposure_fusion at defaults, and the instrumented, otherwise unchanged
spd_mef), and every score the official MATLAB metric code. Python only writes the job
list, starts the MATLAB workers and collects their result.json files.

Outputs: results/explore/<set>/<dataset>/<scene>/<method>/ (fused.png, fused.jpg,
maps/, result.json) and results/explore/<set>/jobs.json. Reruns resume: a job whose
result.json already holds every requested score is skipped by MATLAB.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "explore"
METHODS = ("mertens", "spd_baseline", "spd_robust")
DATASETS = {
    # dataset: (manifest, metric list, exposure-set key or None)
    "mefb": ("mefb", ["mef_ssim"], None),
    "sice": ("sice_study", ["mef_ssim"], "five"),
    "deghostingiqa": ("deghostingiqa_study", ["mef_ssimd", "mef_ssim"], None),
}


def matlab() -> str:
    exe = os.environ.get("MEF_MATLAB") or shutil.which("matlab")
    if not exe or not Path(exe).exists():
        raise SystemExit("set MEF_MATLAB to the matlab executable")
    return exe


def manifest(name: str) -> dict:
    return json.loads((ROOT / "Evaluation/manifests" / f"{name}.json").read_text(encoding="utf-8"))


def scene_inputs(scene: dict, subset: str | None) -> list[str]:
    exposures = scene["exposures"]
    if subset:
        exposures = [exposures[i] for i in scene["extras"]["exposure_sets"][subset]]
    return [e["path"] for e in exposures]


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def explorer_jobs(set_name: str) -> list[dict]:
    """Every scene of the three datasets: both methods with maps, plus published outputs."""
    jobs = []
    for dataset, (man, metrics, subset) in DATASETS.items():
        for scene in manifest(man)["scenes"]:
            inputs = scene_inputs(scene, subset)
            base = OUT / set_name / dataset / scene["id"]
            jobs.append(
                {
                    "id": f"{dataset}/{scene['id']}/inputs",
                    "method": "inputs",
                    "inputs": inputs,
                    "out": rel(base / "inputs"),
                }
            )
            for method in METHODS:
                jobs.append(
                    {
                        "id": f"{dataset}/{scene['id']}/{method}",
                        "method": method,
                        "params": {},
                        "inputs": inputs,
                        "out": rel(base / method),
                        "intermediates": True,
                        "metrics": metrics,
                    }
                )
            # MEFB ships MEF-SSIM for its 21 published outputs (reproduced to 5e-6 in
            # Evaluation/m4/MEF_SSIM_CHECK.md); the dashboard reads those. Score the rest here.
            published = {} if dataset == "mefb" else scene.get("extras", {}).get("fused", {})
            for name, entry in published.items():
                jobs.append(
                    {
                        "id": f"{dataset}/{scene['id']}/published/{name}",
                        "method": "external",
                        "fused": entry["path"],
                        "inputs": inputs,
                        "out": rel(base / "published" / name),
                        "metrics": metrics,  # both metrics: the metric-trust analysis needs them
                    }
                )
    return jobs


# One-at-a-time sweeps around the authors' defaults (PLAN extension, not in the proposal).
MERTENS_GRID = {
    "contrast": [0, 0.5, 2],
    "saturation": [0, 0.5, 2],
    "exposure": [0, 0.5, 2],
    "sigma": [0.1, 0.15, 0.3, 0.4],
    "levels": [2, 4, 6],
}
SPD_GRID = {
    "p": [1, 2, 6, 8],
    "wSize": [11, 15, 31],
    "gSig": [0.1, 0.3, 0.5],
    "lSig": [0.2, 0.3, 1.0],
    "structureThres": [0.6, 0.7, 0.9],
    "consistencyThres": [0.05, 0.15, 0.2],
}


# Full sweep (all scenes): only the settings the quick sweep showed to matter and to
# trade off between datasets (structure threshold; Mertens sigma and exposure exponent).
FULL_GRIDS = {
    "mertens": {"sigma": [0.15, 0.3, 0.4], "exposure": [0, 0.5]},
    "spd_robust": {"structureThres": [0.5, 0.6, 0.7, 0.9]},
}


def settings(method: str, kind: str = "quick") -> list[tuple[str, dict]]:
    if kind == "full":
        out = [("default", {})]
        for name, values in FULL_GRIDS.get(method, {}).items():
            out += [(f"{name}={value}", {name: value}) for value in values]
        return out
    grid = MERTENS_GRID if method == "mertens" else SPD_GRID
    if method == "spd_baseline":  # the robustness thresholds do nothing without replacement
        grid = {k: v for k, v in grid.items() if k not in ("structureThres", "consistencyThres")}
    out = [("default", {})]
    for name, values in grid.items():
        out += [(f"{name}={value}", {name: value}) for value in values]
    return out


def sweep_scenes(kind: str) -> dict[str, list[dict]]:
    """quick: 12 MEFB + 8 SICE + 10 DeghostingIQA scenes (fixed, evenly spaced)."""
    picked = {}
    counts = {"mefb": 12, "sice": 8, "deghostingiqa": 10} if kind == "quick" else None
    for dataset, (man, _, _) in DATASETS.items():
        scenes = manifest(man)["scenes"]
        if counts:
            step = len(scenes) / counts[dataset]
            scenes = [scenes[int(i * step)] for i in range(counts[dataset])]
        picked[dataset] = scenes
    return picked


def sweep_jobs(set_name: str, kind: str) -> list[dict]:
    jobs = []
    for dataset, scenes in sweep_scenes(kind).items():
        man, metrics, subset = DATASETS[dataset]
        methods = ("mertens", "spd_robust") if dataset == "deghostingiqa" or kind == "full" else METHODS
        for scene in scenes:
            inputs = scene_inputs(scene, subset)
            for method in methods:
                for label, params in settings(method, kind):
                    safe = label.replace("=", "-")
                    jobs.append(
                        {
                            "id": f"{dataset}/{scene['id']}/{method}/{label}",
                            "method": method,
                            "params": params,
                            "inputs": inputs,
                            "out": rel(OUT / set_name / dataset / scene["id"] / method / safe),
                            "metrics": metrics[:1],
                            "keep_fused": False,
                        }
                    )
    return jobs


# Two-exposure brackets outside MEFB, to separate "two exposures" from "MEFB" in the
# per-scene setting analysis: each DeghostingIQA scene cut to its darkest and brightest
# photo (by the manifest's mean luma; still moving, scored with MEF-SSIMd) and each SICE
# scene's own two-exposure set [a, e] (static, MEF-SSIM). Robust SPD-MEF at every
# structure threshold of the full sweep, plus Mertens and the baseline at defaults.
TWO_SETS = {
    "deghostingiqa_two": ("deghostingiqa_study", ["mef_ssimd"]),
    "sice_two": ("sice_study", ["mef_ssim"]),
}


def two_inputs(dataset: str, scene: dict) -> list[str]:
    exposures = scene["exposures"]
    if dataset == "sice_two":
        return [exposures[i]["path"] for i in scene["extras"]["exposure_sets"]["two"]]
    by_luma = sorted(exposures, key=lambda e: e["mean_luma"])
    return [by_luma[0]["path"], by_luma[-1]["path"]]


def two_jobs(set_name: str) -> list[dict]:
    jobs = []
    for dataset, (man, metrics) in TWO_SETS.items():
        for scene in manifest(man)["scenes"]:
            inputs = two_inputs(dataset, scene)
            base = OUT / set_name / dataset / scene["id"]
            jobs.append({"id": f"{dataset}/{scene['id']}/inputs/default", "method": "inputs",
                         "inputs": inputs, "out": rel(base / "inputs"), "metrics": []})
            plan = [("mertens", "default", {}), ("spd_baseline", "default", {})]
            plan += [("spd_robust", label, params) for label, params in settings("spd_robust", "full")]
            for method, label, params in plan:
                jobs.append({
                    "id": f"{dataset}/{scene['id']}/{method}/{label}",
                    "method": method,
                    "params": params,
                    "inputs": inputs,
                    "out": rel(base / method / label.replace("=", "-")),
                    "metrics": metrics,
                    "keep_fused": False,
                })
    return jobs


def build(set_name: str) -> list[dict]:
    if set_name == "explorer":
        return explorer_jobs(set_name)
    if set_name == "sweep-two":
        return two_jobs(set_name)
    if set_name.startswith("sweep-"):
        return sweep_jobs(set_name, set_name.split("-", 1)[1])  # quick | full
    raise SystemExit(f"unknown job set {set_name}")


def write_jobs(set_name: str, limit: int | None, datasets: list[str] | None = None) -> Path:
    jobs = build(set_name)
    if datasets:
        jobs = [j for j in jobs if j["id"].split("/", 1)[0] in datasets]
    if limit:
        jobs = jobs[:limit]
    folder = OUT / set_name
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "jobs.json"
    path.write_text(json.dumps(jobs, indent=1), encoding="utf-8")
    print(f"{set_name}: {len(jobs)} jobs -> {rel(path)}")
    return path


def run(set_name: str, workers: int, limit: int | None, datasets: list[str] | None) -> None:
    path = write_jobs(set_name, limit, datasets)
    for done in path.parent.glob("jobs.json.worker*.done"):
        done.unlink()
    logs = []
    procs = []
    for w in range(1, workers + 1):
        log = (path.parent / f"worker{w}.log").open("w")
        logs.append(log)
        command = f"addpath('matlab'); explore_batch('{rel(path)}', {w}, {workers})"
        procs.append(
            subprocess.Popen(
                [matlab(), "-batch", command],
                cwd=ROOT,
                stdout=log,
                stderr=subprocess.STDOUT,
                env={**os.environ, "OMP_NUM_THREADS": "4"},
            )
        )
    start = time.time()
    for p in procs:
        p.wait()
    for log in logs:
        log.close()
    summary = collect(set_name)
    print(
        f"{set_name}: {summary['ok']}/{summary['jobs']} ok, {summary['failed']} failed, "
        f"{(time.time() - start) / 60:.1f} min"
    )


def collect(set_name: str) -> dict:
    jobs = json.loads((OUT / set_name / "jobs.json").read_text(encoding="utf-8"))
    ok = failed = 0
    for job in jobs:
        folder = ROOT / job["out"]
        if (folder / "result.json").exists():
            ok += 1
        elif (folder / "error.json").exists():
            failed += 1
    summary = {"jobs": len(jobs), "ok": ok, "failed": failed}
    (OUT / set_name / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return summary


def summarise(set_name: str) -> dict:
    """Per dataset, method and parameter: mean score per value and the paired difference
    to the default with a 95% percentile bootstrap interval (2,000 resamples, seed 0).
    Writes results/explore/sweeps.json (read by the dashboard) and returns it."""
    import random
    import statistics

    jobs = build(set_name)  # every job of the set, whichever subset the last run wrote
    scores: dict = {}
    for job in jobs:
        result = ROOT / job["out"] / "result.json"
        if not result.exists():
            continue
        try:
            r = json.loads(result.read_text(encoding="utf-8"))
        except ValueError:  # an interrupted write; the job reruns on the next pass
            continue
        dataset, scene, method, label = job["id"].split("/", 3)
        if not job["metrics"]:
            continue
        metric = job["metrics"][0]
        value = r.get("scores", {}).get(metric)
        if value is None:
            continue
        scores.setdefault(dataset, {}).setdefault(method, {}).setdefault(label, {})[scene] = value
    rng = random.Random(0)
    out = {"datasets": {}, "labels": {}, "metric": {}, "scenes": {}, "per_scene": scores}
    for dataset, methods in scores.items():
        base = dataset.removesuffix("_two")
        out["labels"][dataset] = {"mefb": "MEFB", "sice": "SICE", "deghostingiqa": "DeghostingIQA"}[base] + (
            ", two exposures" if dataset.endswith("_two") else "")
        out["metric"][dataset] = DATASETS[base][1][0].replace("_", "-").upper().replace("MEF-SSIMD", "MEF-SSIMd")
        out["scenes"][dataset] = len(methods.get("mertens", {}).get("default", {}))
        out["datasets"][dataset] = {}
        for method, labels in methods.items():
            default = labels.get("default", {})
            grid = MERTENS_GRID if method == "mertens" else SPD_GRID
            if set_name.endswith(("-full", "-two")):
                grid = FULL_GRIDS.get(method, {})
            defaults = {"contrast": 1, "saturation": 1, "exposure": 1, "sigma": 0.2, "levels": "auto",
                        "p": 4, "wSize": 21, "gSig": 0.2, "lSig": 0.5, "structureThres": 0.8,
                        "consistencyThres": 0.1}
            params = {}
            for name, values in grid.items():
                rows = []
                for value in sorted(set(values) | ({defaults[name]} if defaults[name] != "auto" else set()),
                                    key=lambda v: (isinstance(v, str), v)):
                    label = "default" if value == defaults[name] else f"{name}={value}"
                    if label not in labels:
                        continue
                    common = sorted(set(labels[label]) & set(default))
                    if not common:
                        continue
                    diffs = [labels[label][s] - default[s] for s in common]
                    boots = sorted(
                        statistics.fmean(rng.choice(diffs) for _ in diffs) for _ in range(2000)
                    )
                    rows.append({
                        "value": value, "default": label == "default", "n": len(common),
                        "mean": statistics.fmean(labels[label][s] for s in common),
                        "diff": statistics.fmean(diffs), "ci": [boots[49], boots[1949]],
                        "wins": sum(d > 1e-9 for d in diffs), "losses": sum(d < -1e-9 for d in diffs),
                    })
                if name == "levels" and "default" in labels:
                    rows.append({"value": "auto", "default": True, "n": len(default),
                                 "mean": statistics.fmean(default.values()), "diff": 0.0, "ci": [0, 0],
                                 "wins": 0, "losses": 0})
                if len(rows) > 1:
                    params[name] = rows
            out["datasets"][dataset][method] = params
    name = "sweeps.json" if set_name == "sweep-quick" else f"{set_name.replace('-', '_')}.json"
    (OUT / name).write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("action", choices=("jobs", "run", "collect", "summarise"))
    parser.add_argument("set", help="explorer | sweep-quick | sweep-full | sweep-two")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--datasets", nargs="*", help="restrict to these datasets")
    args = parser.parse_args()
    if args.action == "jobs":
        write_jobs(args.set, args.limit, args.datasets)
    elif args.action == "run":
        run(args.set, args.workers, args.limit, args.datasets)
    elif args.action == "summarise":
        summary = summarise(args.set)
        print({d: list(m) for d, m in summary["datasets"].items()})
    else:
        print(collect(args.set))


if __name__ == "__main__":
    sys.exit(main())
