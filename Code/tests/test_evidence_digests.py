"""The regeneration record's evidence digests must be the same on every operating system.

The record on main was made on Windows; on Linux the dashboard recomputed different
digests for byte-identical evidence (capitalised case files sorted first, numbers.json
checked out with LF instead of CRLF), so CO1 showed "evidence missing"."""

import hashlib
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("check_provenance", ROOT / "scripts" / "check_provenance.py")
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)


def make_root(tmp_path: Path, numbers: bytes) -> Path:
    for study in checks.STUDIES:
        cases = tmp_path / "results" / study / "run" / "cases"
        cases.mkdir(parents=True)
        for name in ("Zebra--mertens.json", "apple--mertens.json", "Mango--mertens.json"):
            (cases / name).write_bytes(name.encode())
        (cases.parent / "scores.csv").write_bytes(b"scene,score\r\n")
    (tmp_path / "Evaluation/validation").mkdir(parents=True)
    (tmp_path / "Evaluation/validation/REPORT.md").write_text("Commit `abc123`\n", encoding="utf-8")
    (tmp_path / "results/validation/abc123").mkdir(parents=True)
    (tmp_path / "results/validation/abc123/pairs.csv").write_bytes(b"pair\r\n")
    (tmp_path / "Evaluation/analysis").mkdir(parents=True)
    (tmp_path / "Evaluation/analysis/numbers.json").write_bytes(numbers)
    return tmp_path


def test_case_files_hash_in_case_insensitive_order(tmp_path, monkeypatch):
    root = make_root(tmp_path, b"{}\n")
    monkeypatch.setattr(checks, "cited_run", lambda r, study: r / "results" / study / "run")
    expected = hashlib.sha256()
    for name in ("apple--mertens.json", "Mango--mertens.json", "Zebra--mertens.json"):
        expected.update(name.encode() + b"\0" + name.encode())
    expected.update(b"scores.csv\0scene,score\r\n")
    assert checks.evidence_digests(root)["static"] == expected.hexdigest()


def test_numbers_digest_ignores_line_endings(tmp_path, monkeypatch):
    monkeypatch.setattr(checks, "cited_run", lambda r, study: r / "results" / study / "run")
    lf = checks.evidence_digests(make_root(tmp_path / "lf", b'{\n  "a": 1\n}\n'))["numbers"]
    crlf = checks.evidence_digests(make_root(tmp_path / "crlf", b'{\r\n  "a": 1\r\n}\r\n'))["numbers"]
    assert lf == crlf == hashlib.sha256(b'{\r\n  "a": 1\r\n}\r\n').hexdigest()
