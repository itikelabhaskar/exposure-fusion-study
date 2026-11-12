"""Which uncommitted changes make a run dirty (review 3 verification, finding 9)."""

from types import SimpleNamespace

from mef.experiments import provenance


def state_with(monkeypatch, status: str) -> dict:
    def fake_run(args, **kwargs):
        out = status if "status" in args else "0123456789abcdef\n"
        return SimpleNamespace(stdout=out, returncode=0)

    monkeypatch.setattr(provenance.subprocess, "run", fake_run)
    return provenance.git_state()


def test_runtime_validator_change_is_dirty(monkeypatch):
    assert state_with(monkeypatch, " M Evaluation/runtime/timing_checks.py\n")["dirty"]
    assert state_with(monkeypatch, " M Evaluation/runtime/benchmark.py\n")["dirty"]


def test_generated_report_change_is_not_dirty(monkeypatch):
    state = state_with(monkeypatch, " M Evaluation/runtime/REPORT.md\n")
    assert not state["dirty"]
    assert state["untracked_elsewhere"] == ["Evaluation/runtime/REPORT.md"]
