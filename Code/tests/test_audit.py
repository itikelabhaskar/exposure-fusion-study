"""The run audit shared by the provenance checker, the dashboard and the regeneration
comparison refuses incomplete or invalid evidence (independent review 3, findings 1-3)."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("checks", ROOT / "scripts" / "check_provenance.py")
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)

HEADER = "id,case,metric,target,score,seconds,error,runtime\n"
CONFIG = b'[study]\nkind = "dynamic"\n'
CASES = {
    "a--mertens": {
        "id": "a--mertens",
        "method": "mertens",
        "params": {},
        "targets": [{"name": "own", "metric": "mef_ssimd"}],
    },
    "a--pub-X": {
        "id": "a--pub-X",
        "method": "published:X",
        "params": {},
        "targets": [{"name": "own", "metric": "mef_ssimd"}],
    },
}
GOOD = [
    "a--mertens__own,a--mertens,mef_ssimd,own,0.9,1,,matlab",
    "a--pub-X__own,a--pub-X,mef_ssimd,own,0.8,1,,matlab",
]


@pytest.fixture
def tree(tmp_path, monkeypatch):
    """A one-scene 'dynamic' run that passes; tests then break one thing."""
    monkeypatch.setattr(checks, "at_commit", lambda root, commit, path: CONFIG)
    monkeypatch.setattr(
        checks, "expected_graph", lambda config: (CASES, checks.engine.job_table(CASES.values()))
    )
    report = tmp_path / "Evaluation" / "dynamic" / "REPORT.md"
    report.parent.mkdir(parents=True)
    report.write_text("Run `results/dynamic/run` (commit `x`)\n", encoding="utf-8")
    run = tmp_path / "results" / "dynamic" / "run"
    (run / "cases").mkdir(parents=True)
    (run / "fused").mkdir()
    prov = {
        "git": {"commit": "x", "dirty": False},
        "config_path": "configs/dynamic.toml",
        "config_sha256": hashlib.sha256(CONFIG).hexdigest(),
        "manifests": {},
        "config": {"study": {"kind": "dynamic"}},
    }
    (run / "provenance.json").write_text(json.dumps(prov))
    (run / "summary.json").write_text(json.dumps({"complete": True}))
    for case_id, data in (("a--mertens", b"ours"), ("a--pub-X", b"theirs")):
        (run / "fused" / f"{case_id}.png").write_bytes(data)
        record = {
            "id": case_id,
            "method": CASES[case_id]["method"],
            "params": {},
            "status": "ok",
            "fused": f"results/dynamic/run/fused/{case_id}.png",
            "fused_sha256": hashlib.sha256(data).hexdigest(),
        }
        (run / "cases" / f"{case_id}.json").write_text(json.dumps(record))
    scores(run, GOOD)
    return tmp_path, run


def scores(run: Path, rows: list[str]) -> None:
    (run / "scores.csv").write_text(HEADER + "".join(r + "\n" for r in rows))


def audit(root: Path) -> tuple[dict, list[str]]:
    return checks.audit_study(root, "dynamic")


def test_complete_run_passes_and_counts_generated_and_supplied(tree):
    result, problems = audit(tree[0])
    assert problems == []
    assert {k: v[0] for k, v in result["cases"].items()} == {
        "a--mertens": "generated",
        "a--pub-X": "supplied",
    }


def test_missing_or_tampered_image_fails(tree):
    root, run = tree
    (run / "fused" / "a--pub-X.png").write_bytes(b"other")  # supplied images are hashed too
    (run / "fused" / "a--mertens.png").unlink()
    problems = audit(root)[1]
    assert sum("image missing or not its recorded hash" in p for p in problems) == 2


def test_relabelled_method_fails(tree):
    root, run = tree
    path = run / "cases" / "a--mertens.json"
    record = json.loads(path.read_text())
    record["method"] = "published:invented"
    path.write_text(json.dumps(record))
    assert any("method differs" in p for p in audit(root)[1])


def test_undisclosed_failure_fails_and_disclosed_does_not(tree, monkeypatch):
    root, run = tree
    for case_id in ("a--mertens", "a--pub-X"):
        path = run / "cases" / f"{case_id}.json"
        record = json.loads(path.read_text())
        path.write_text(json.dumps({**record, "status": "error"}))
    scores(run, [])
    problems = audit(root)[1]
    assert sum("undisclosed failed case" in p for p in problems) == 2
    monkeypatch.setitem(checks.DISCLOSED_FAILURES, "dynamic", {"a--mertens", "a--pub-X"})
    problems = audit(root)[1]
    assert problems == ["dynamic: undisclosed failed case a--mertens"]  # not published


@pytest.mark.parametrize(
    "rows, expected",
    [
        (["a--mertens__own,a--mertens,mef_ssimd,own,nan,1,,matlab", GOOD[1]], "non-finite"),
        ([GOOD[0], GOOD[0], GOOD[1]], "duplicate score"),
        ([GOOD[0]], "owed jobs without a valid score"),
        ([GOOD[0].replace("mef_ssimd", "mef_ssim"), GOOD[1]], "differs from the job"),
        ([GOOD[0].replace("matlab", "octave"), GOOD[1]], "differs from the job"),
        ([*GOOD, "z__own,z,mef_ssimd,own,0.5,1,,matlab"], "not owed"),
    ],
)
def test_bad_score_rows_fail(tree, rows, expected):
    root, run = tree
    scores(run, rows)
    assert any(expected in p for p in audit(root)[1])


def test_empty_or_incomplete_run_fails(tree):
    root, run = tree
    for path in (run / "cases").glob("*.json"):
        path.unlink()
    scores(run, [])
    (run / "summary.json").write_text(json.dumps({"complete": True}))
    assert any("case records differ" in p for p in audit(root)[1])


def test_malformed_evidence_is_a_problem_not_a_crash(tree):
    root, run = tree
    (run / "provenance.json").write_text("{not json")
    assert audit(root)[1][0].startswith("dynamic: unreadable evidence")


def test_embedded_config_must_match_the_committed_file(tree):
    root, run = tree
    prov = json.loads((run / "provenance.json").read_text())
    prov["config"] = {"study": {"kind": "dynamic"}, "methods": []}
    (run / "provenance.json").write_text(json.dumps(prov))
    assert any("embedded config differs" in p for p in audit(root)[1])


def test_malformed_validation_table_is_a_problem_not_an_exit(tmp_path):
    report = tmp_path / "Evaluation" / "validation" / "REPORT.md"
    report.parent.mkdir(parents=True)
    report.write_text("Commit `abc123`\n", encoding="utf-8")
    run = tmp_path / "results" / "validation" / "abc123"
    run.mkdir(parents=True)
    (run / "provenance.json").write_text(json.dumps({"git": {"commit": "abc123", "dirty": False}}))
    (run / "pairs.csv").write_text("scene,pixels\nbuilding,1\n", encoding="utf-8")
    problems = checks.check_validation(tmp_path)
    assert "validation: pairs are not exactly the 100 MEFB scenes, once each" in problems
    assert "validation: pairs.csv columns differ from the validation schema" in problems
