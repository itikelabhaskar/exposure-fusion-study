"""Run one study from its TOML config: fuse per scene in parallel, then score officially.

    uv run python -m mef.experiments configs/static.toml [--plan] [--limit N]

Layout: results/<study>/<name>-<config hash>-<commit>/ with
- provenance.json   config text and hash, commit, environment, worker counts;
- cases/<id>.json   one record per fused case (status, fused file, timing, diagnostics,
                    the metric jobs it needs), written atomically when the case finishes;
- fused/<id>.png    the RGB8 image the metric scores (PROTOCOL.md D6, D7);
- scores.csv        one row per metric job, appended chunk by chunk;
- summary.json      expected / attempted / valid / failed counts (PROTOCOL.md D8).

The directory name fixes config and commit, so rerunning the same command resumes:
finished cases and scored jobs are skipped, everything else runs. A dirty tree is
refused unless --allow-dirty, which is recorded and gives a separate directory.
"""

import csv
import importlib
import json
import math
import os
import subprocess
import time
import tomllib
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

from mef.data.io import write_image
from mef.data.loader import load_stack
from mef.data.manifest import load_manifest
from mef.metrics import bridge
from mef.metrics.diagnostics import diagnose

from .methods import fuse, quantize
from .provenance import REPO, environment, git_state, sha256_bytes, sha256_path, write_json

STUDIES = {
    "static": "mef.experiments.studies.static",
    "dynamic": "mef.experiments.studies.dynamic",
    "exposure": "mef.experiments.studies.exposure",
    "misalignment": "mef.experiments.studies.misalignment",
    "ablation": "mef.experiments.studies.ablation",
    "shake": "mef.experiments.studies.shake",
}
THREAD_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
# Code and definitions whose change can change a number. Bookkeeping (this engine,
# reports, the dashboard) is excluded, so editing it does not force a recompute.
RESULT_PATHS = (
    "Code/mef/fusion",
    "Code/mef/data",
    "Code/mef/align",
    "Code/mef/metrics",
    "Code/mef/experiments/methods.py",
    "Code/mef/experiments/studies",
    "matlab",
    "Evaluation/manifests",
)
SCORE_COLUMNS = ("id", "case", "metric", "target", "score", "seconds", "error", "runtime")


def load_config(path: Path) -> tuple[dict, str]:
    text = Path(path).read_text(encoding="utf-8")
    return tomllib.loads(text), text


def run_dir_for(config: dict, text: str, git: dict, limit: int | None) -> Path:
    name = f"{config['study']['name']}-{sha256_bytes(text.encode())[:8]}-{git['commit'][:8]}"
    if git["dirty"]:
        name += "-dirty"
    if limit:
        name += f"-audit{limit}"
    return REPO / "results" / config["study"]["kind"] / name


# --- worker side ------------------------------------------------------------------


def _worker_init() -> None:
    import cv2

    cv2.setNumThreads(1)


def case_record(case: dict, scene_id: str, **fields) -> dict:
    return {
        "id": case["id"],
        "scene": scene_id,
        "method": case.get("method"),
        "params": case.get("params", {}),
        "condition": case.get("condition", {}),
        **fields,
    }


def save_fused(run_dir: Path, case_id: str, image: np.ndarray, crops: dict | None) -> dict:
    """Write the RGB8 output and return its path, hash and diagnostics on those pixels."""
    path = run_dir / "fused" / f"{case_id}.png"
    write_image(path, image)
    return {
        "fused": path.relative_to(REPO).as_posix(),
        "fused_sha256": sha256_path(path),
        "diagnostics": diagnose(quantize(image).astype(np.float64), crops),
    }


def standard_task(task: dict, run_dir: Path, extra=None) -> int:
    """Fuse every case of one scene from manifest files and record it.

    Each case names exposure `indices` into the scene and metric `targets`, each with its
    own exposure indices; job inputs are those exact files (PROTOCOL.md D6). `extra(case,
    image, scene)` may add study-specific fields (e.g. reference PSNR/SSIM).
    """
    scene = load_manifest(task["manifest"]).scene(task["scene"])
    stacks: dict[tuple, np.ndarray] = {}
    written = 0
    for case in task["cases"]:
        indices = tuple(case.get("indices") or range(scene.k))
        try:
            if indices not in stacks:
                stacks[indices] = load_stack(scene, indices=indices)
            begin = time.perf_counter()
            image = fuse(case["method"], stacks[indices], case.get("params"))
            seconds = time.perf_counter() - begin
            fields = save_fused(run_dir, case["id"], image, task.get("crops"))
            jobs = []
            for target in case["targets"]:
                inputs = [scene.exposures[i].path for i in target["indices"]]
                jobs.append(
                    {
                        "id": f"{case['id']}__{target['name']}",
                        "metric": target["metric"],
                        "target": target["name"],
                        "fused": fields["fused"],
                        "inputs": inputs,
                    }
                )
            if extra is not None:
                fields.update(extra(case, image, scene))
            record = case_record(
                case, scene.id, status="ok", single_call_seconds=seconds, jobs=jobs, **fields
            )
        except Exception as error:  # a failed case is a recorded result, never skipped
            record = case_record(case, task["scene"], status="error", error=repr(error), jobs=[])
            record["traceback"] = traceback.format_exc(limit=5)
        write_json(run_dir / "cases" / f"{case['id']}.json", record)
        written += 1
    return written


def _run_task(kind: str, task: dict, run_dir: str) -> tuple[str, int]:
    module = importlib.import_module(STUDIES[kind])
    return task["scene"], module.run_task(task, Path(run_dir))


# --- parent side ------------------------------------------------------------------


def expected_jobs(case: dict) -> list[str]:
    """Job IDs a case owes, from the task graph (not from what survived on disk)."""
    return [f"{case['id']}__{t['name']}" for t in case["targets"]]


def job_table(cases) -> dict:
    """{job id: (case id, target, metric)} for every job the given cases owe."""
    return {
        f"{c['id']}__{t['name']}": (c["id"], t["name"], t["metric"])
        for c in cases
        for t in c["targets"]
    }


def row_matches(row: dict, identity: tuple) -> bool:
    """A score row is the job it claims: same case, target and metric, scored in MATLAB
    (PROTOCOL.md D1: every reported score comes from the official MATLAB code)."""
    case, target, metric = identity
    return (
        row.get("case") == case
        and row.get("target") == target
        and row.get("metric") == metric
        and row.get("runtime") == "matlab"
    )


def _valid_record(run_dir: Path, path: Path) -> bool:
    """A finished case: parseable, and an output this run wrote still has its recorded hash."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if record.get("status") != "ok":
        return "status" in record
    target = (REPO / str(record.get("fused", ""))).resolve()
    if not target.is_relative_to(run_dir.resolve()):
        return True  # a published file scored in place; its manifest pins the hash
    return target.exists() and sha256_path(target) == record.get("fused_sha256")


def _done_cases(run_dir: Path) -> set[str]:
    """Cases to skip on resume; an invalid record is deleted with its score rows."""
    done, redo = set(), set()
    for path in (run_dir / "cases").glob("*.json"):
        (done if _valid_record(run_dir, path) else redo).add(path.stem)
    for case_id in redo:
        (run_dir / "cases" / f"{case_id}.json").unlink(missing_ok=True)
    if redo:
        _write_scores(run_dir, [r for r in _score_rows(run_dir) if r["case"] not in redo])
        print(f"  {len(redo)} invalid case records will be redone")
    return done


def _records(run_dir: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in (run_dir / "cases").glob("*.json")]


def _score_rows(run_dir: Path) -> list[dict]:
    path = run_dir / "scores.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _valid_score(row: dict) -> bool:
    try:
        return not row["error"] and math.isfinite(float(row["score"]))
    except (TypeError, ValueError):
        return False


def _write_scores(run_dir: Path, rows: list[dict]) -> None:
    path = run_dir / "scores.csv"
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=SCORE_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, path)


def _complete_row(row: dict) -> bool:
    """Every field was written: identity consistent, a known runtime, a finite timing.

    A row cut anywhere (even just after its score, or inside the runtime name) fails."""
    if any(row.get(c) is None for c in SCORE_COLUMNS) or None in row:
        return False
    if row["id"] != f"{row['case']}__{row['target']}" or not row["metric"]:
        return False
    if row["runtime"] not in ("matlab", "octave"):
        return False
    try:
        seconds = float(row["seconds"])
    except ValueError:
        return False
    return math.isfinite(seconds) and seconds >= 0


def _terminal(row: dict) -> bool:
    """A finished job: a complete row with a finite score or a recorded error."""
    return _complete_row(row) and (_valid_score(row) or bool(row["error"]))


def _scored(run_dir: Path, owed: dict | None = None) -> set[str]:
    """Jobs with a terminal score row. Truncated rows, and rows whose case, target, metric
    or runtime differ from the job they claim to be (owed: job_table), are dropped so they
    are rescored; rows of jobs outside `owed` are kept untouched."""
    owed = owed or {}

    def keep(row: dict) -> bool:
        identity = owed.get(row.get("id"))
        return _terminal(row) and (identity is None or row_matches(row, identity))

    rows = _score_rows(run_dir)
    unique = {r["id"]: r for r in rows if keep(r)}
    if len(unique) != len(rows):
        _write_scores(run_dir, list(unique.values()))
    return set(unique)


def _append_scores(run_dir: Path, rows: list[dict]) -> None:
    path = run_dir / "scores.csv"
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=SCORE_COLUMNS)
        if new:
            writer.writeheader()
        writer.writerows(rows)
        handle.flush()
        os.fsync(handle.fileno())


def score_jobs(run_dir: Path, jobs: list[dict], workers: int, chunk: int) -> None:
    owed = {j["id"]: (j["id"].split("__")[0], j["target"], j["metric"]) for j in jobs}
    done = _scored(run_dir, owed)
    pending = [j for j in jobs if j["id"] not in done]
    runtime = bridge.find_runtime("matlab")  # PROTOCOL.md D1: every reported score
    for metric in sorted({j["metric"] for j in pending}):
        todo = [j for j in pending if j["metric"] == metric]
        for start in range(0, len(todo), chunk):
            part = todo[start : start + chunk]
            batch = [
                bridge.Job(j["id"], REPO / j["fused"], tuple(REPO / p for p in j["inputs"]))
                for j in part
            ]
            stamp = time.strftime("%Y%m%d-%H%M%S")
            frame = bridge.score(
                batch,
                metric,
                workers=workers,
                runtime=runtime,
                log_dir=run_dir / "logs" / f"{metric}-{start:05d}-{stamp}",
            )
            by_id = {j["id"]: j for j in part}
            rows = []
            for _, row in frame.iterrows():
                job = by_id[row["id"]]
                rows.append(
                    {
                        "id": row["id"],
                        "case": job["id"].split("__")[0],
                        "metric": metric,
                        "target": job["target"],
                        "score": row["score"],
                        "seconds": row["seconds"],
                        "error": row["error"],
                        "runtime": row["runtime"],
                    }
                )
            _append_scores(run_dir, rows)
            print(f"  scored {metric} {start + len(part)}/{len(todo)}", flush=True)


def summarise(run_dir: Path, tasks: list[dict]) -> dict:
    """Counts against the committed task graph (PROTOCOL.md D8)."""
    cases = {c["id"]: c for t in tasks for c in t["cases"]}
    records = {r["id"]: r for r in _records(run_dir) if r["id"] in cases}
    ok = {i for i, r in records.items() if r["status"] == "ok"}
    owed = {j for i in cases for j in expected_jobs(cases[i])}
    owed_by_ok = {j for i in ok for j in expected_jobs(cases[i])}
    rows = {r["id"]: r for r in _score_rows(run_dir)}
    valid = {j for j in owed_by_ok if j in rows and _valid_score(rows[j])}
    summary = {
        "cases_expected": len(cases),
        "cases_attempted": len(records),
        "cases_ok": len(ok),
        "cases_failed": len(records) - len(ok),
        "jobs_expected": len(owed),
        "jobs_scored": len(owed_by_ok & set(rows)),
        "jobs_valid": len(valid),
        "jobs_failed": len(owed) - len(valid),
        "unexpected_score_rows": len(set(rows) - owed),
    }
    summary["complete"] = len(records) == len(cases) and owed_by_ok <= set(rows)
    write_json(run_dir / "summary.json", summary)
    return summary


def fingerprint(commit: str = "HEAD") -> str:
    """Hash of the committed code and definitions that can change a result."""
    trees = [
        subprocess.run(
            ["git", "-C", str(REPO), "rev-parse", f"{commit}:{path}"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        for path in RESULT_PATHS
    ]
    return sha256_bytes(" ".join(trees).encode())


def run(
    config_path: Path,
    *,
    allow_dirty: bool = False,
    limit: int | None = None,
    plan: bool = False,
    score: bool = True,
    fusion_workers: int = 6,
    metric_workers: int = 6,
    chunk: int = 48,
    run_dir: Path | None = None,
    summarise_only: bool = False,
) -> Path | None:
    if not 1 <= fusion_workers <= 6 or not 1 <= metric_workers <= 8:
        raise SystemExit("PROTOCOL.md P2 caps: 1-6 fusion processes, 1-8 metric workers")
    config, text = load_config(config_path)
    kind = config["study"]["kind"]
    module = importlib.import_module(STUDIES[kind])
    tasks = module.tasks(config)
    required = config["study"].get("required_scenes")
    if required and len(tasks) < required:
        raise SystemExit(f"{kind}: {len(tasks)} scenes < the committed minimum {required}")
    if limit:
        tasks = tasks[:limit]
    expected = sum(len(t["cases"]) for t in tasks)
    if plan:
        jobs = sum(len(expected_jobs(c)) for t in tasks for c in t["cases"])
        print(f"{kind}: {len(tasks)} scenes, {expected} cases, {jobs} metric jobs")
        return None
    if summarise_only:  # recount an existing run; computes nothing
        summary = summarise(Path(run_dir), tasks)
        print(json.dumps(summary))
        return Path(run_dir)
    git = git_state()
    if git["dirty"] and not allow_dirty:
        raise SystemExit("working tree is dirty; commit first or pass --allow-dirty")
    run_dir = Path(run_dir) if run_dir else run_dir_for(config, text, git, limit)
    provenance = {
        "study": kind,
        "config_path": Path(config_path).resolve().relative_to(REPO).as_posix(),
        "config_sha256": sha256_bytes(text.encode()),
        "config": config,
        "git": git,
        "allow_dirty": allow_dirty,
        "audit_limit": limit,
        "environment": environment(),
        "matlab": bridge.find_runtime("matlab").executable,
        "matlab_version": bridge.find_runtime("matlab").version(),
        "result_fingerprint": fingerprint(),
        "fusion_workers": fusion_workers,
        "metric_workers": metric_workers,
        "manifests": {
            name: sha256_path(REPO / "Evaluation/manifests" / f"{name}.json")
            for name in sorted({t["manifest"] for t in tasks})
        },
    }
    if (run_dir / "provenance.json").exists():
        old = json.loads((run_dir / "provenance.json").read_text(encoding="utf-8"))
        if (
            old["config_sha256"] != provenance["config_sha256"]
            or old["manifests"] != provenance["manifests"]
        ):
            raise SystemExit(f"{run_dir} exists with a different config or manifest")
        recorded = old.get("result_fingerprint") or fingerprint(old["git"]["commit"])
        if recorded != provenance["result_fingerprint"]:
            raise SystemExit(f"{run_dir}: result-affecting code changed since it started")
        print(f"resuming {run_dir.relative_to(REPO)}")
    else:
        write_json(run_dir / "provenance.json", provenance)
    done = _done_cases(run_dir)
    pending = []
    for task in tasks:
        left = [c for c in task["cases"] if c["id"] not in done]
        if left:
            pending.append({**task, "cases": left})
    print(f"{kind}: {len(tasks)} scenes, {expected} cases, {len(pending)} scenes to fuse")
    for name in THREAD_ENV:
        os.environ[name] = "1"
    if pending:
        with ProcessPoolExecutor(fusion_workers, initializer=_worker_init) as pool:
            futures = [pool.submit(_run_task, kind, t, str(run_dir)) for t in pending]
            for count, future in enumerate(as_completed(futures), 1):
                scene, written = future.result()
                print(f"  fused {scene}: {written} cases ({count}/{len(pending)})", flush=True)
    if score:
        jobs = [j for r in _records(run_dir) for j in r.get("jobs", [])]
        score_jobs(run_dir, jobs, metric_workers, chunk)
    summary = summarise(run_dir, tasks)
    print(json.dumps(summary))
    return run_dir
