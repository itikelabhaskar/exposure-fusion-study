"""Runtime benchmark resume and audit (Evaluation/runtime/timing_checks.py): torn rows never
crash a resume and never count as timed (independent review 3, finding 4)."""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEADER = "dataset,scene,long_side,height,width,k,method,repeat,seconds,megapixels\n"


def load(name: str):
    path = ROOT / "Evaluation" / "runtime" / f"{name}.py"
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(path.parent))
    return module


checks = load("timing_checks")


def cell(scene="s", side=1024, method="mertens", repeats=range(5), seconds="0.5"):
    return "".join(
        f"sice,{scene},{side},683,1024,5,{method},{r},{seconds},0.699392\n" for r in repeats
    )


def write(tmp_path, body: str) -> Path:
    path = tmp_path / "repeats.csv"
    path.write_text(HEADER + body, encoding="utf-8")
    return path


def test_whole_cell_is_complete(tmp_path):
    complete, rows = checks.read_cells(write(tmp_path, cell()))
    assert set(complete) == {("s", "1024", "mertens")} and len(rows) == 5


def test_row_torn_after_method_is_incomplete_not_a_crash(tmp_path):
    path = write(tmp_path, cell() + "sice,t,1024,683,1024,5,mertens\n")
    complete, rows = checks.read_cells(path)
    assert set(complete) == {("s", "1024", "mertens")} and len(rows) == 6


def test_empty_seconds_in_last_repeat_is_incomplete(tmp_path):
    body = cell(scene="t", repeats=range(4)) + "sice,t,1024,683,1024,5,mertens,4,,0.699392\n"
    complete, _ = checks.read_cells(write(tmp_path, body))
    assert complete == {}


def test_duplicate_or_nonfinite_repeats_are_incomplete(tmp_path):
    body = cell(repeats=[0, 1, 2, 3, 3]) + cell(scene="u", seconds="nan")
    complete, _ = checks.read_cells(write(tmp_path, body))
    assert complete == {}


def provenance(tmp_path, dirty=False, cells=1, shape=(5, 683, 1024, 3)):
    prov = {
        "git": {"dirty": dirty},
        "cells_expected": cells,
        "stacks": {"s@1024": {"shape": list(shape)}},
    }
    (tmp_path / "provenance.json").write_text(json.dumps(prov), encoding="utf-8")


def test_check_run_needs_every_expected_cell_and_a_clean_tree(tmp_path):
    owed = {("s", "1024", "mertens")}
    write(tmp_path, cell() + "sice,t,1024,683,1024,5,mertens\n")
    provenance(tmp_path)
    assert checks.check_run(tmp_path, owed) == ["torn rows or cells without exactly repeats 0-4"]
    write(tmp_path, cell())
    assert checks.check_run(tmp_path, owed) == []
    provenance(tmp_path, dirty=True, cells=2)
    assert len(checks.check_run(tmp_path, owed)) == 2


def test_invented_cells_fail_against_the_expected_graph(tmp_path):
    write(tmp_path, cell(scene="invented"))
    provenance(tmp_path)
    assert checks.check_run(tmp_path, {("s", "1024", "mertens")})


def test_geometry_must_match_the_recorded_stack(tmp_path):
    write(tmp_path, cell())
    provenance(tmp_path, shape=(3, 683, 1024, 3))
    assert checks.check_run(tmp_path, {("s", "1024", "mertens")}) == [
        "s@1024: geometry differs from the recorded stack"
    ]


def test_bad_geometry_or_megapixels_is_not_a_whole_row(tmp_path):
    bad = [
        "sice,s,1024,-683,1024,5,mertens,{r},0.5,0.699392\n",
        "sice,s,1024,683,1024,0,mertens,{r},0.5,0.699392\n",
        "sice,s,1024,683,1024,5,mertens,{r},0.5,nan\n",
        "sice,s,1024,683,1024,5,mertens,{r},0.5,0.5\n",
    ]
    for line in bad:
        body = "".join(line.format(r=r) for r in range(5))
        complete, _ = checks.read_cells(write(tmp_path, body))
        assert complete == {}, line


def test_expected_cells_come_from_the_committed_manifests():
    cells = checks.expected_cells(ROOT)
    assert len(cells) == 56  # (5 MEFB + 3 SICE x 3 sides) stacks x 4 methods


def test_resume_drops_torn_and_partial_cells(tmp_path):
    benchmark = load("benchmark")
    body = cell() + cell(scene="t", repeats=range(4)) + "sice,t,1024,683,1024,5,mertens,4,"
    path = write(tmp_path, body)
    assert benchmark.complete_cells(path) == {("s", "1024", "mertens")}
    complete, rows = checks.read_cells(path)  # the file now holds only whole cells
    assert set(complete) == {("s", "1024", "mertens")} and len(rows) == 5
