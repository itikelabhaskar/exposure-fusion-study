"""Compare a fresh regeneration with the production results (CO1, PROTOCOL.md P10).

    uv run python scripts/compare_regeneration.py <fresh clone root>

Both trees are first audited on their own by scripts/check_provenance.py, against the
task graph each run's recorded definition owes: exactly the expected case records, with
the expected method, parameters and condition; every image file hashed; only the
disclosed failure; every owed job scored once, completely, finitely, in MATLAB, as the job
it claims to be; the validation table exactly the 100 MEFB scenes with recomputing
decisions. The clone's reports must cite runs of its own, made at its HEAD.
Then the trees are compared: every case's outcome and image hash, every score, every
validation value, and numbers.json key by key (same keys; every value equal except run
paths, commits and timings, VOLATILE; NaN never counts as equal). Every number the
report and slides cite must be present in both. The record states how the clone was
made (origin, whether the commit is on the remote, shared folders), the production runs
it covers and digests of the evidence, so the dashboard can tell whether it still
describes the current evidence. Writes
Evaluation/project/REGENERATION.md and exits 1 on any difference.
"""

import json
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_provenance as checks  # noqa: E402

# keys whose values legitimately differ between machines or runs: the run directory and
# commit, and every timing (seconds, their spreads, per-megapixel rates, machine load)
VOLATILE = {"run", "commit", "seconds", "sd_over_scenes", "repeat_sd", "per_mp"}
DOCUMENTS = ("Project Report/report/report.tex", "Project Report/report/sections", "Project Report/slides/slides.tex")


def volatile(key: str) -> bool:
    return key.split(".")[-1] in VOLATILE or key.startswith("runtime.load.")


def git(root: Path, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    return out.stdout.strip()


def cited_numbers() -> set[str]:
    """Every \\R{key} the report and slides use."""
    keys = set()
    for name in DOCUMENTS:
        path = ROOT / name
        for tex in sorted(path.glob("*.tex")) if path.is_dir() else [path]:
            keys |= set(re.findall(r"\\R\{([^}]+)\}", tex.read_text(encoding="utf-8")))
    return keys


def flatten(value, prefix=""):
    if isinstance(value, dict):
        for key, inner in value.items():
            yield from flatten(inner, f"{prefix}.{key}" if prefix else str(key))
    elif isinstance(value, list):
        for i, inner in enumerate(value):
            yield from flatten(inner, f"{prefix}.{i}")
    else:
        yield prefix, value


def equal(a, b) -> bool:
    """Equal values; NaN is never equal (no stable number is NaN in a valid analysis)."""
    return a == b and not (isinstance(a, float) and math.isnan(a))


def clone_facts(fresh: Path, head: str) -> list[str]:
    """How the clone was made, stated from git and the filesystem (no URL is printed)."""
    origin = git(fresh, "remote", "get-url", "origin")
    local = bool(origin) and Path(origin).exists() and Path(origin).resolve() == ROOT.resolve()
    remote = "origin/main" in git(ROOT, "branch", "-r", "--contains", head)
    shared = sorted(
        str(p.relative_to(fresh)).replace("\\", "/")
        for top in (fresh, fresh / "data")
        if top.is_dir()
        for p in top.iterdir()
        if p.is_junction() or p.is_symlink()
    )
    return [
        f"- Origin: {'a local clone of this checkout' if local else 'another repository'}; "
        f"commit `{head[:12]}` {'is' if remote else 'is NOT'} on this checkout's "
        "`origin/main`, so its tracked files are those of the pushed commit.",
        f"- Shared with this checkout (links, not copies): {', '.join(shared) or 'nothing'}. "
        "They hold the downloaded datasets and pinned external code, checked by SHA-256 in "
        "the `verify` step; the download step itself was not repeated. `results/` is the "
        "clone's own.",
    ]


def main() -> int:
    fresh = Path(sys.argv[1]).resolve()
    head = git(fresh, "rev-parse", "HEAD")
    problems, rows, production = [], [], []
    totals = dict.fromkeys(("cases", "generated", "supplied", "failed", "jobs", "scores"), 0)
    for study in checks.STUDIES:
        a, b = checks.cited_run(ROOT, study), checks.cited_run(fresh, study)
        if a.resolve() == b.resolve() or not b.is_dir():
            raise SystemExit(f"{study}: the clone's report does not cite a run of its own")
        if json.loads((b / "provenance.json").read_text())["git"]["commit"] != head:
            raise SystemExit(f"{study}: the clone's run was not made at its HEAD {head[:12]}")
        production.append(a.relative_to(ROOT).as_posix())
        ra, pa = checks.audit_study(ROOT, study)
        rb, pb = checks.audit_study(fresh, study)
        problems += [f"production {p}" for p in pa] + [f"clone {p}" for p in pb]
        kinds = {"generated": 0, "supplied": 0, "failed": 0}
        for case_id in sorted(set(ra["cases"]) | set(rb["cases"])):
            outcome = ra["cases"].get(case_id)
            if outcome is None or outcome != rb["cases"].get(case_id):
                problems.append(f"{study}: {case_id} differs between the trees")
            else:
                kinds[outcome[0]] += 1
        same = sum(1 for j, s in ra["scores"].items() if rb["scores"].get(j) == s)
        if not (same == len(ra["scores"]) == len(rb["scores"])):
            problems.append(f"{study}: scores differ ({same} equal)")
        cases = len(ra["cases"])
        rows.append(
            f"| {study} | {cases} | {kinds['generated']} | {kinds['supplied']} "
            f"| {kinds['failed']} | {len(ra['scores'])} / {len(rb['scores'])} | {same} |"
        )
        for key, value in (("cases", cases), ("jobs", len(ra["scores"])), ("scores", same)):
            totals[key] += value
        for kind, count in kinds.items():
            totals[kind] += count
    problems += [f"production {p}" for p in checks.check_validation(ROOT)]
    problems += [f"clone {p}" for p in checks.check_validation(fresh)]
    va, vb = (
        {r["scene"]: {k: v for k, v in r.items() if "seconds" not in k} for r in rows_}
        for rows_ in (checks.validation_rows(ROOT)[0], checks.validation_rows(fresh)[0])
    )
    if va != vb:
        problems.append("validation: agreement values differ between the trees")
    na = dict(flatten(json.loads((ROOT / "Evaluation/analysis/numbers.json").read_text())))
    nb = dict(flatten(json.loads((fresh / "Evaluation/analysis/numbers.json").read_text())))
    if set(na) != set(nb):
        problems.append("numbers.json: the trees have different keys")
    missing = sorted(k for k in cited_numbers() if k not in na or k not in nb)
    problems += [f"numbers.json: cited number `{k}` missing" for k in missing]
    stable = [k for k in na if not volatile(k)]
    differ = [k for k in stable if k not in nb or not equal(na[k], nb[k])]
    problems += [f"numbers.json: `{k}`: {na[k]} vs {nb.get(k)}" for k in differ]
    verdict = (
        "**every expected case, image, score and report number reproduced**."
        if not problems
        else f"**{len(problems)} differences or defects** (the first 40 are listed above)."
    )
    lines = [
        "# Fresh-clone regeneration (CO1)",
        "",
        "Generated by `scripts/compare_regeneration.py`; do not edit.",
        "",
        f"Clone `{fresh.name}` at commit `{head[:12]}`, regenerated with "
        "`scripts/reproduce_all.py` from its first step to its last.",
        "",
        *clone_facts(fresh, head),
        "",
        "Both trees were audited against the task graph by `scripts/check_provenance.py`, "
        "then compared. Generated: images fused by our code. Supplied: database outputs, "
        "scored as published. Failed: the disclosed unreadable published output.",
        "",
        "| Study | Expected cases | Generated, bit-identical | Supplied, identical "
        "| Failed (disclosed) | Scores (production / clone) | Equal scores |",
        "|---|---|---|---|---|---|---|",
        *rows,
        f"| total | {totals['cases']} | {totals['generated']} | {totals['supplied']} "
        f"| {totals['failed']} | {totals['jobs']} | {totals['scores']} |",
        "",
        f"Validation (CO2): {len(va)} MEFB pairs in each tree, each once; every agreement "
        f"value identical: {'yes' if va == vb else 'no'} (author timings excluded).",
        "",
        f"Report numbers: {len(stable) - len(differ)} of {len(stable)} identical, including "
        f"all {len(cited_numbers())} the report and slides cite; the other "
        f"{len(na) - len(stable)} are run paths, commits and timings, which differ by design.",
        "",
        "Production runs covered: " + ", ".join(f"`{p}`" for p in production) + ".",
        "",
        "Evidence digests (sha256; the dashboard recomputes them): "
        + ", ".join(f"{k} `{v}`" for k, v in checks.evidence_digests(ROOT).items())
        + ".",
        "",
        *[f"- {p}" for p in problems[:40]],
        *([""] if problems else []),
        f"Verdict: {verdict}",
    ]
    text = "\n".join(lines) + "\n"
    (ROOT / "Evaluation/project/REGENERATION.md").write_text(text, encoding="utf-8")
    print(text)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
