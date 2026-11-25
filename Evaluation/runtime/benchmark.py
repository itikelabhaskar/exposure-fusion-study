"""CO7 runtime: both methods on identical inputs, one process, one thread (PROTOCOL.md P8).

    uv run python Evaluation/runtime/benchmark.py

Timing set (fixed before any timing): the first five misalignment-study MEFB pairs at
native size (K = 2), and the first three ablation SICE scenes on their five-exposure set
at long sides 512, 1024 and 2048 px (K = 5). Methods: Mertens, SPD-MEF baseline and
robust (ours), and OpenCV MergeMertens as a library reference point. Each call fuses an
in-memory stack (no file I/O) with default parameters; one warm-up call, then five timed
repeats with time.perf_counter. Numerical threads are fixed to one. CPU load is sampled
before and after, so a "quiet machine" is measured, not assumed.

Writes results/runtime/<commit>/: repeats.csv (every timed repeat, with its cell; one
fsynced append per cell) and provenance.json. Resume: a cell counts as done only with
exactly repeats 0..4, every row whole and finite; torn or malformed rows make their cell
incomplete, and it is timed again. The run's identity (commit, environment, and the hash
of every prepared stack) is saved before any timing and must match on resume, so retained
cells are never relabelled with another environment. Each invocation appends its own CPU
load samples. Load attribution is best effort: an interruption between a cell's append and
its invocation record's update leaves that cell counted by no invocation, and runs made
before 2026-11-12 carry no invocation records. Refuses a dirty tree: these are reported
numbers.
"""

import os

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_name] = "1"

import csv  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402

import cv2  # noqa: E402
from timing_checks import COLUMNS, METHODS, REPEATS, read_cells, stack_keys  # noqa: E402

from mef.data.loader import load_stack  # noqa: E402
from mef.data.manifest import load_manifest  # noqa: E402
from mef.experiments.methods import fuse  # noqa: E402
from mef.experiments.provenance import REPO, environment, git_state, write_json  # noqa: E402


def cpu_load() -> float:
    """Machine-wide CPU load in percent: Windows' LoadPercentage, elsewhere the one-minute
    load average over the logical CPUs; NaN if neither is available."""
    if os.name == "nt":
        command = (
            "(Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average"
        )
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command], capture_output=True, text=True
        ).stdout.strip()
        return float(out) if out else float("nan")
    try:
        return 100.0 * os.getloadavg()[0] / (os.cpu_count() or 1)
    except (AttributeError, OSError):
        return float("nan")


def complete_cells(path) -> set:
    """Cells already timed; rows of incomplete or torn cells are removed (atomically)."""
    complete, rows = read_cells(path)
    if sum(len(g) for g in complete.values()) != len(rows):
        tmp = path.with_suffix(".tmp")
        with tmp.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            writer.writeheader()
            for group in complete.values():
                writer.writerows(group)
        os.replace(tmp, path)
    return set(complete)


def cells():
    """(dataset, scene, long side, exposure entries, cap) for every timing stack, in the
    order timing_checks.stack_keys defines from the committed manifests."""
    mefb, subset = load_manifest("mefb"), load_manifest("sice_subset")
    for dataset, scene_id, side in stack_keys(REPO):
        if dataset == "mefb":
            yield dataset, mefb.scene(scene_id), side, None, None
        else:
            scene = subset.scene(scene_id)
            yield dataset, scene, side, scene.extras["exposure_sets"]["five"], side


def main() -> None:
    git = git_state()
    if git["dirty"]:
        raise SystemExit("runtime numbers are reported results: commit first (clean tree)")
    cv2.setNumThreads(1)
    out = REPO / "results" / "runtime" / git["commit"][:8]
    out.mkdir(parents=True, exist_ok=True)
    path, prov_path = out / "repeats.csv", out / "provenance.json"
    env = environment()
    prov = json.loads(prov_path.read_text()) if prov_path.exists() else None
    if prov is None and path.exists():
        raise SystemExit(f"{path} has timings but no saved identity: move it aside to restart")
    if prov is not None and (prov["git"]["commit"] != git["commit"] or prov["environment"] != env):
        raise SystemExit(f"{out} was timed in another environment: move it aside to restart")
    if prov is None:
        prov = {
            "git": git,
            "environment": env,
            "threads": 1,
            "repeats": REPEATS,
            "warmup": 1,
            "parameters": "implementation defaults (mef.experiments.methods)",
            "stacks": {},
            "invocations": [],
            "cells_expected": None,
            "cells_finished": 0,
        }
    done = complete_cells(path)  # incomplete or torn cells are removed and timed again
    invocation = {"started": time.strftime("%Y-%m-%dT%H:%M:%S"), "load_before": cpu_load()}
    invocation.update(load_after=None, cells_timed=0, finished=False)
    prov.setdefault("invocations", []).append(invocation)  # saved before any timing
    expected, timed = 0, 0
    for dataset, scene, side, indices, cap in cells():
        stack = load_stack(scene, indices=indices, max_side=cap)
        key = f"{scene.id}@{side}"
        identity = {
            "sha256_float32": hashlib.sha256(stack.tobytes()).hexdigest(),
            "shape": list(stack.shape),
        }
        if prov["stacks"].setdefault(key, identity) != identity:
            raise SystemExit(f"{key}: the prepared stack differs from the one already timed")
        write_json(prov_path, prov)  # identity saved before this stack is timed
        megapixels = stack.shape[1] * stack.shape[2] / 1e6
        for method in METHODS:
            expected += 1
            if (scene.id, str(side), method) in done:
                continue
            fuse(method, stack)  # warm-up
            rows = []
            for repeat in range(REPEATS):
                begin = time.perf_counter()
                fuse(method, stack)
                rows.append(
                    {
                        "dataset": dataset,
                        "scene": scene.id,
                        "long_side": side,
                        "height": stack.shape[1],
                        "width": stack.shape[2],
                        "k": stack.shape[0],
                        "method": method,
                        "repeat": repeat,
                        "seconds": time.perf_counter() - begin,
                        "megapixels": megapixels,
                    }
                )
            new = not path.exists()
            with path.open("a", newline="", encoding="utf-8") as handle:  # one cell at a time
                writer = csv.DictWriter(handle, fieldnames=COLUMNS)
                if new:
                    writer.writeheader()
                writer.writerows(rows)
                handle.flush()
                os.fsync(handle.fileno())
            timed += 1
            invocation["cells_timed"] = timed
            write_json(prov_path, prov)  # this invocation's record covers the new cell
            mean = sum(r["seconds"] for r in rows) / REPEATS
            print(f"{dataset} {scene.id} {side}px {method}: {mean:.3f} s", flush=True)
    invocation.update(load_after=cpu_load(), finished=True)
    timing = [i for i in prov["invocations"] if i["cells_timed"]]
    if timing:  # the load around the invocations that actually timed cells
        prov["load_before"] = timing[0]["load_before"]
        prov["load_after"] = timing[-1]["load_after"]
    prov["cells_expected"] = expected
    prov["cells_finished"] = len(complete_cells(path))
    write_json(prov_path, prov)


if __name__ == "__main__":
    main()
