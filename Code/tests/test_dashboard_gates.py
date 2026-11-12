"""The dashboard shows met/pass only when each evidence file passes its own check
(independent review 3, finding 2)."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("dashboard", ROOT / "scripts" / "build_dashboard.py")
dashboard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dashboard)

RECORD = "Evaluation/project/REGENERATION.md"
GOOD = "Verdict: **every expected case, image, score and report number reproduced**.\n"
STUDIES = ("static", "misalignment", "dynamic", "exposure", "ablation")


def reports(run_suffix: str) -> dict:
    return {
        f"Evaluation/{s}/REPORT.md": f"Run `results/{s}/{s}-{run_suffix}` (commit `x`)\n"
        for s in STUDIES
    }


DIGESTS = {"static": "a" * 64, "numbers": "b" * 64}


def covered(run_suffix: str, digests: dict = DIGESTS) -> str:
    runs = ", ".join(f"`results/{s}/{s}-{run_suffix}`" for s in STUDIES)
    listed = ", ".join(f"{k} `{v}`" for k, v in digests.items())
    return f"# x\n\nProduction runs covered: {runs}.\n\nEvidence digests: {listed}.\n\n"


def gate(tmp_path, monkeypatch, files: dict, evidence: list) -> str:
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    monkeypatch.setattr(dashboard, "ROOT", tmp_path)
    monkeypatch.setattr(dashboard.check_provenance, "evidence_digests", lambda root: DIGESTS)
    dashboard.evidence_problems.cache_clear()
    return dashboard.evidence_state({"state": "met", "evidence": evidence})


def test_regeneration_record_must_reproduce_the_runs_cited_now(tmp_path, monkeypatch):
    files = reports("new")
    assert gate(tmp_path, monkeypatch, {**files, RECORD: covered("new") + GOOD}, [RECORD]) == "met"
    stale = {**files, RECORD: covered("old") + GOOD}
    assert gate(tmp_path, monkeypatch, stale, [RECORD]) == "evidence missing"
    negative = {**files, RECORD: covered("new") + "Verdict: **3 differences or defects**.\n"}
    assert gate(tmp_path, monkeypatch, negative, [RECORD]) == "evidence missing"
    changed = {**files, RECORD: covered("new", {"static": "c" * 64}) + GOOD}
    assert gate(tmp_path, monkeypatch, changed, [RECORD]) == "evidence missing"


def test_malformed_evidence_downgrades_instead_of_crashing(tmp_path, monkeypatch):
    assert gate(tmp_path, monkeypatch, {RECORD: ""}, [RECORD]) == "evidence missing"


def test_missing_evidence_downgrades(tmp_path, monkeypatch):
    assert gate(tmp_path, monkeypatch, {}, ["Project Report/report/report.pdf"]) == "evidence missing"
