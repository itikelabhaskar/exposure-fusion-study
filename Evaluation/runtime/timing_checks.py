"""Read-only checks of runtime benchmark output (repeats.csv, provenance.json).

Shared by Evaluation/runtime/benchmark.py (resume), Evaluation/analysis/analyze.py and
scripts/check_provenance.py; standard library only, so importing it has no side effects.
"""

import csv
import json
import math

REPEATS = 5
METHODS = ("mertens", "spd_baseline", "spd_robust", "merge_mertens")
# timing set, fixed before any timing (benchmark.py docstring): the first five
# misalignment-study MEFB pairs at native size, the first three ablation SICE scenes at
# three long sides
MEFB_SCENES, SICE_SCENES, SICE_SIDES = 5, 3, (512, 1024, 2048)
COLUMNS = (
    "dataset",
    "scene",
    "long_side",
    "height",
    "width",
    "k",
    "method",
    "repeat",
    "seconds",
    "megapixels",
)


def _row_ok(row: dict) -> bool:
    """Every column written; repeat an integer; positive integer geometry; finite positive
    timing and megapixels equal to height x width."""
    if None in row or any(row.get(c) in (None, "") for c in COLUMNS):
        return False
    try:
        int(row["repeat"])
        height, width, k = int(row["height"]), int(row["width"]), int(row["k"])
        seconds, megapixels = float(row["seconds"]), float(row["megapixels"])
    except ValueError:
        return False
    return (
        min(height, width, k) > 0
        and math.isfinite(seconds)
        and seconds > 0
        and abs(megapixels - height * width / 1e6) < 1e-9
    )


def stack_keys(root) -> list[tuple[str, str, int]]:
    """(dataset, scene, long side) of every timing stack, from the committed manifests."""
    misalignment = json.loads((root / "Evaluation/manifests/misalignment_scenes.json").read_text())
    mefb = {s["id"]: s for s in json.loads((root / "Evaluation/manifests/mefb.json").read_text())["scenes"]}
    keys = [
        ("mefb", scene, max(mefb[scene]["width"], mefb[scene]["height"]))
        for scene in misalignment["scenes"][:MEFB_SCENES]
    ]
    ablation = json.loads((root / "Evaluation/manifests/ablation_scenes.json").read_text())
    keys += [("sice", s, side) for s in ablation["sice"][:SICE_SCENES] for side in SICE_SIDES]
    return keys


def expected_cells(root) -> set:
    """(scene, long side, method) of every cell the benchmark owes."""
    return {(scene, str(side), m) for _, scene, side in stack_keys(root) for m in METHODS}


def read_cells(path) -> tuple[dict, list[dict]]:
    """(complete cells -> their rows, all rows); read-only. A complete cell has exactly
    repeats 0..REPEATS-1 and only whole rows."""
    if not path.exists():
        return {}, []
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    groups = {}
    for row in rows:
        key = (row.get("scene"), row.get("long_side"), row.get("method"))
        groups.setdefault(key, []).append(row)
    complete = {
        cell: group
        for cell, group in groups.items()
        if all(_row_ok(r) for r in group)
        and sorted(int(r["repeat"]) for r in group) == list(range(REPEATS))
    }
    return complete, rows


def check_run(run_dir, expected: set | None = None) -> list[str]:
    """Read-only audit of a finished benchmark (used by the analysis and the checker):
    clean tree, whole cells, exactly the expected cells, and every cell's geometry equal to
    the prepared stack recorded in provenance.json."""
    prov_path = run_dir / "provenance.json"
    if not prov_path.exists():
        return ["no provenance.json (benchmark not finished)"]
    prov = json.loads(prov_path.read_text())
    complete, rows = read_cells(run_dir / "repeats.csv")
    problems = []
    if prov["git"]["dirty"]:
        problems.append("made from a dirty tree")
    if sum(len(g) for g in complete.values()) != len(rows):
        problems.append("torn rows or cells without exactly repeats 0-4")
    owed = expected if expected is not None else set(complete)
    if set(complete) != owed or prov.get("cells_expected") != len(owed):
        problems.append(f"{len(complete)} complete cells; {len(owed)} expected")
    for (scene, side, _), group in complete.items():
        shapes = {(int(r["k"]), int(r["height"]), int(r["width"])) for r in group}
        stack = prov.get("stacks", {}).get(f"{scene}@{side}", {}).get("shape")
        if len(shapes) != 1 or stack is None or list(shapes.pop()) + [3] != stack:
            problems.append(f"{scene}@{side}: geometry differs from the recorded stack")
    return problems
