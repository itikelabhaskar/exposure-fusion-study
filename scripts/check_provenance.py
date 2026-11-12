"""Check that every reported number traces to a clean, complete run (PROTOCOL.md section 2, V6).

    uv run python scripts/check_provenance.py

For each generated study report (Evaluation/<study>/REPORT.md) it finds the run directory the
report cites and checks it against the task graph the study's definition owes (built from
the config the run recorded), not against what survived on disk:
- the run is complete (summary.json) and was made from a clean tree;
- its config hash equals the config file committed at the run's commit;
- its manifest hashes equal the manifests committed at that commit;
- exactly the expected case records, each once, each with the expected method,
  parameters and condition;
- every failed case is a disclosed failure of a published output (DISCLOSED_FAILURES);
- every successful case's image file exists and hashes to its recorded sha256 (our fused
  images and the supplied database outputs alike);
- exactly the jobs owed by the successful cases, each scored once, every row complete,
  finite, and the job it claims to be (case, target, metric), from MATLAB.
The validation report: its run is clean, covers every MEFB scene exactly once, and its
decisions recompute from the raw CSV. The runtime report: the benchmark's own validator,
against the expected cell graph. Missing or malformed evidence is a problem, never a crash.
The same audits serve the dashboard gates and the regeneration comparison, on any tree.
Exits 1 on any failure.
"""

import csv
import hashlib
import importlib
import importlib.util
import json
import math
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Code"))

from mef.data.manifest import load_manifest  # noqa: E402
from mef.experiments import engine  # noqa: E402

STUDIES = ("static", "misalignment", "dynamic", "exposure", "ablation")
# failures a report discloses; nothing else may fail. One DeghostingIQA output is
# truncated upstream (Evaluation/dynamic/REPORT.md).
DISCLOSED_FAILURES = {"dynamic": {"Wroclav--pub-Pece10"}}
MALFORMED = (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, subprocess.CalledProcessError)
# the columns Evaluation/validation/validate.py writes to pairs.csv; every value but the two
# text fields must be a finite number
VALIDATION_FIELDS = (
    "scene",
    "pixels",
    "mertens_author_psnr",
    "mertens_author_max",
    "mertens_opencv_psnr",
    "mertens_opencv_max",
    "mertens_shipped_psnr",
    "mertens_shipped_max",
    "spd_baseline_psnr",
    "spd_baseline_max",
    "spd_baseline_seconds_authors",
    "published_port_baseline_psnr",
    "published_authors_baseline_psnr",
    "spd_robust_psnr",
    "spd_robust_max",
    "spd_robust_seconds_authors",
    "published_port_robust_psnr",
    "published_authors_robust_psnr",
    "published_format",
)
TEXT_FIELDS = ("scene", "published_format")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def at_commit(root: Path, commit: str, path: str) -> bytes:
    index = root / "Evaluation/project/run-definitions.json"
    if index.is_file():
        archived = json.loads(index.read_text(encoding="utf-8")).get(commit)
        if archived is not None:
            # These measured runs pin their config and manifest contents by Git blob ID.
            return subprocess.check_output(["git", "-C", str(root), "cat-file", "blob", archived[path]])
    return subprocess.run(
        ["git", "-C", str(root), "show", f"{commit}:{path}"], capture_output=True, check=True
    ).stdout


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cited_run(root: Path, study: str) -> Path:
    text = (root / "Evaluation" / study / "REPORT.md").read_text(encoding="utf-8")
    return root / re.search(r"Run `(results/[^`]+)`", text).group(1)


def expected_graph(config: dict) -> tuple[dict, dict]:
    """(case id -> expected case, job id -> (case, target, metric)) for a study config."""
    tasks = importlib.import_module(engine.STUDIES[config["study"]["kind"]]).tasks(config)
    cases = {c["id"]: c for t in tasks for c in t["cases"]}
    return cases, engine.job_table(cases.values())


def audit_study(root: Path, study: str) -> tuple[dict, list[str]]:
    """({"cases": id -> (kind, sha256), "scores": job -> score}, problems) for the run the
    study's report cites in `root`. kind: generated, supplied (published:...) or failed."""
    try:
        return _audit_study(root, study)
    except MALFORMED as error:
        return {"cases": {}, "scores": {}}, [f"{study}: unreadable evidence ({error!r})"[:200]]


def _audit_study(root: Path, study: str) -> tuple[dict, list[str]]:
    run = cited_run(root, study)
    problems = []
    summary = json.loads((run / "summary.json").read_text())
    prov = json.loads((run / "provenance.json").read_text())
    commit = prov["git"]["commit"]
    if not summary["complete"]:
        problems.append("run incomplete")
    if prov["git"]["dirty"] or prov.get("allow_dirty") or prov.get("audit_limit"):
        problems.append("run made from a dirty tree or limited")
    config_blob = at_commit(root, commit, prov["config_path"])
    unix = config_blob.replace(b"\r\n", b"\n")
    if prov["config_sha256"] not in (sha256(config_blob), sha256(unix)):
        problems.append("config differs from the committed file")
    # the graph comes from the committed, hash-checked file, never from the copy embedded
    # in provenance.json, which must agree with it
    config = tomllib.loads(unix.decode("utf-8"))
    if prov.get("config") != config:
        problems.append("embedded config differs from the committed file")
    for name, digest in prov["manifests"].items():
        blob = at_commit(root, commit, f"Evaluation/manifests/{name}.json")
        if digest not in (sha256(blob), sha256(blob.replace(b"\n", b"\r\n"))):
            problems.append(f"manifest {name} differs from the committed file")
    # Stored runs keep their exact measured config. Resolve the two input-file
    # fields in the current layout only after checking those original bytes.
    for key in ("scenes_file", "camera_audit"):
        value = config["study"].get(key)
        if isinstance(value, str) and value.startswith("manifests/"):
            config["study"][key] = "Evaluation/" + value
    cases, owed = expected_graph(config)
    records = {}
    for path in (run / "cases").glob("*.json"):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["id"] in records:
            problems.append(f"duplicate case {record['id']}")
        records[record["id"]] = record
    if set(records) != set(cases):
        problems.append(f"case records differ from the {len(cases)} the definition owes")
    disclosed = DISCLOSED_FAILURES.get(study, set())
    outcome = {}
    for case_id, record in records.items():
        case = cases.get(case_id)
        if case is None:
            continue
        for field in ("method", "params", "condition"):
            if record.get(field, {} if field != "method" else None) != case.get(field, {}):
                problems.append(f"{case_id}: {field} differs from the definition")
        published = str(case["method"]).startswith("published:")
        if record["status"] != "ok":
            if case_id not in disclosed or not published:
                problems.append(f"undisclosed failed case {case_id}")
            outcome[case_id] = ("failed", None)
            continue
        digest = file_sha256(root / record["fused"])
        if digest is None or digest != record.get("fused_sha256"):
            problems.append(f"{case_id}: image missing or not its recorded hash")
        outcome[case_id] = ("supplied" if published else "generated", digest)
    failed = {c for c, (kind, _) in outcome.items() if kind == "failed"}
    owed_now = {j: i for j, i in owed.items() if i[0] not in failed}
    scores = {}
    with (run / "scores.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            job = row.get("id")
            if job in scores:
                problems.append(f"duplicate score {job}")
            identity = owed_now.get(job)
            if identity is None:
                problems.append(f"score for a job not owed: {job}")
            elif not (engine._terminal(row) and engine._valid_score(row)):
                problems.append(f"incomplete or non-finite score {job}")
            elif not engine.row_matches(row, identity):
                problems.append(f"{job}: case, target, metric or runtime differs from the job")
            else:
                scores[job] = float(row["score"])
    if set(scores) != set(owed_now):
        problems.append(f"{len(set(owed_now) - set(scores))} owed jobs without a valid score")
    return {"cases": outcome, "scores": scores}, [f"{study}: {p}" for p in problems]


def evidence_digests(root: Path) -> dict:
    """sha256 of the evidence a regeneration record certifies, per study run (its case
    records and scores), the validation table and numbers.json; the dashboard recomputes
    them to tell whether a record still describes the current evidence.

    The digests must not depend on the operating system. Case files are hashed in
    case-insensitive name order (the order Windows' pathlib sorts them in, where the
    recorded digests were made; a plain sorted() puts capitals first on Linux and macOS).
    numbers.json is tracked text, which git checks out with CRLF on Windows and LF
    elsewhere, so it is hashed with its line endings normalised to CRLF."""
    digests = {}
    for study in STUDIES:
        run = cited_run(root, study)
        digest = hashlib.sha256()
        cases = sorted((run / "cases").glob("*.json"), key=lambda p: (p.name.casefold(), p.name))
        for path in cases + [run / "scores.csv"]:
            digest.update(path.name.encode() + b"\0" + path.read_bytes())
        digests[study] = digest.hexdigest()
    report = (root / "Evaluation/validation/REPORT.md").read_text(encoding="utf-8")
    commit = re.search(r"Commit `([0-9a-f]+)`", report).group(1)
    pairs = [p for p in (root / "results/validation").glob("*/pairs.csv")]
    pairs = [p for p in pairs if commit.startswith(p.parent.name)]
    digests["validation"] = file_sha256(pairs[0]) if len(pairs) == 1 else None
    numbers = root / "Evaluation/analysis/numbers.json"
    digests["numbers"] = (
        hashlib.sha256(numbers.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest()
        if numbers.is_file()
        else None
    )
    return digests


def check_study(report: Path) -> list[str]:
    root, study = report.parents[2], report.parent.name
    return audit_study(root, study)[1]


def validation_rows(root: Path) -> tuple[list[dict], dict]:
    """(rows of pairs.csv, provenance) of the validation run the report cites."""
    report = root / "Evaluation/validation/REPORT.md"
    commit = re.search(r"Commit `([0-9a-f]+)`", report.read_text(encoding="utf-8")).group(1)
    runs = [
        p
        for p in (root / "results/validation").glob("*/provenance.json")
        if json.loads(p.read_text())["git"]["commit"].startswith(commit)
    ]
    if len(runs) != 1:
        raise ValueError(f"{len(runs)} validation runs for the cited commit")
    with (runs[0].parent / "pairs.csv").open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle)), json.loads(runs[0].read_text())


def check_validation(root: Path = ROOT) -> list[str]:
    """The cited validation run is clean, covers every MEFB scene once, and its decisions
    recompute from its raw CSV."""
    try:
        raw, prov = validation_rows(root)
        problems = ["run made from a dirty tree"] if prov["git"]["dirty"] else []
        scenes = [r.get("scene") for r in raw]
        expected = {s.id for s in load_manifest("mefb").scenes}
        if len(scenes) != len(set(scenes)) or set(scenes) != expected:
            problems.append(f"pairs are not exactly the {len(expected)} MEFB scenes, once each")
        if any(tuple(r) != VALIDATION_FIELDS or None in r.values() for r in raw):
            problems.append("pairs.csv columns differ from the validation schema")
        else:
            numeric = [k for k in VALIDATION_FIELDS if k not in TEXT_FIELDS]
            if not all(math.isfinite(float(r[k])) for r in raw for k in numeric):
                problems.append("pairs.csv holds a non-finite value")
        if problems:  # decide() needs a well-formed, complete table
            return [f"validation: {p}" for p in problems]
        validate = load("validate", ROOT / "Evaluation/validation/validate.py")
        rows = [
            {k: v if k in ("scene", "published_format") else float(v) for k, v in r.items()}
            for r in raw
        ]
        recomputed = validate.decide(rows, expected)
        for key in ("spd_baseline", "spd_robust"):
            if recomputed[key]["decision"] != prov["decisions"][key]["decision"]:
                problems.append(f"{key} decision does not recompute")
        if (
            recomputed["published_variant"]["verdict"]
            != prov["decisions"]["published_variant"]["verdict"]
        ):
            problems.append("published-variant verdict does not recompute")
    except MALFORMED as error:
        problems = [f"unreadable evidence ({error!r})"[:200]]
    return [f"validation: {p}" for p in problems]


def check_runtime(root: Path = ROOT) -> list[str]:
    """The run the runtime report cites passes the benchmark's own validator, against the
    cell graph the benchmark's definition owes."""
    report = root / "Evaluation/runtime/REPORT.md"
    if not report.exists():
        return []
    try:
        text = report.read_text(encoding="utf-8")
        match = re.search(r"Raw repeats: `(results/runtime/[^`/]+)/repeats.csv`", text)
        if not match:
            return ["runtime: the report cites no run"]
        checks = load("timing_checks", ROOT / "Evaluation/runtime/timing_checks.py")
        problems = checks.check_run(root / match.group(1), checks.expected_cells(root))
    except MALFORMED as error:
        problems = [f"unreadable evidence ({error!r})"[:200]]
    return [f"runtime: {p}" for p in problems]


def main() -> int:
    problems = check_validation() + check_runtime()
    for study in STUDIES:
        problems += check_study(ROOT / "Evaluation" / study / "REPORT.md")
    for line in problems:
        print(f"FAIL {line}")
    print(f"provenance: {len(STUDIES) + 2} reports checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
