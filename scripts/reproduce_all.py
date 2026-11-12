"""Regenerate every reported result from a clean checkout (CO1).

    uv run python scripts/reproduce_all.py --plan            # list the steps
    uv run python scripts/reproduce_all.py                   # run everything, in order
    uv run python scripts/reproduce_all.py --only static dynamic
    uv run python scripts/reproduce_all.py --workers 3       # fewer parallel workers
    uv run python scripts/reproduce_all.py --from misalignment

Prerequisites: `uv sync`; MATLAB R2026b with the Image Processing Toolbox; 7-Zip; then
`uv run python scripts/fetch_external.py` for the pinned code and datasets (see
Project Report/REPRODUCE.md). Every step is resumable: rerunning skips finished work.

Definition steps (derived inputs, crops, scene selections, camera audit) regenerate
committed files; the run stops if any of them comes out different from the committed
version, because a study's definition must never change silently.
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable]
STUDY = [*PY, "-m", "mef.experiments"]

STEPS = [
    ("verify", [*PY, "scripts/verify_data.py"], False),
    (
        "inputs",
        [*PY, "scripts/prepare_study_inputs.py", "mefb-check", "deghostingiqa", "sice"],
        True,
    ),
    ("crops", [*PY, "scripts/select_study_crops.py"], True),
    ("selections", [*PY, "scripts/select_misalignment_scenes.py"], True),
    ("camera", [*PY, "scripts/audit_camera_motion.py"], True),
    ("validation", [*PY, "Evaluation/validation/validate.py"], False),
    ("static", [*STUDY, "configs/static.toml"], False),
    ("misalignment", [*STUDY, "configs/misalignment.toml"], False),
    ("dynamic", [*STUDY, "configs/dynamic.toml"], False),
    ("exposure", [*STUDY, "configs/exposure.toml"], False),
    ("ablation", [*STUDY, "configs/ablation.toml"], False),
    ("runtime", [*PY, "Evaluation/runtime/benchmark.py"], False),
    ("analysis", [*PY, "Evaluation/analysis/analyze.py"], False),
    ("report", [*PY, "Project Report/build.py"], False),
    ("dashboard", [*PY, "scripts/build_dashboard.py"], False),
]


def committed_definitions_unchanged() -> bool:
    out = subprocess.run(
        ["git", "status", "--porcelain", "--", "Evaluation/manifests"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    if out:
        print(f"definition files changed:\n{out}")
    return not out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--only", nargs="+", choices=[s[0] for s in STEPS])
    parser.add_argument("--from", dest="start", choices=[s[0] for s in STEPS])
    parser.add_argument(
        "--workers",
        type=int,
        choices=range(1, 7),
        metavar="1-6",
        help="fusion processes and MATLAB metric workers per study (default 6); lower it on "
        "a machine with less than 32 GB of memory. Results do not depend on it.",
    )
    args = parser.parse_args()
    names = [s[0] for s in STEPS]
    chosen = STEPS
    if args.only:
        chosen = [s for s in STEPS if s[0] in args.only]
    elif args.start:
        chosen = STEPS[names.index(args.start) :]
    for name, command, _ in chosen:
        print(
            f"{name:13s} {' '.join(Path(c).name if i == 0 else c for i, c in enumerate(command))}"
        )
    if args.plan:
        return 0
    for name, command, defines in chosen:
        if args.workers and command[:3] == STUDY:
            command = [*command, "--fusion-workers", str(args.workers)]
            command += ["--metric-workers", str(args.workers)]
        begin = time.time()
        print(f"\n=== {name}", flush=True)
        if subprocess.run(command, cwd=ROOT).returncode:
            print(f"step {name} failed")
            return 1
        if defines and not committed_definitions_unchanged():
            print(f"step {name} did not reproduce its committed definition")
            return 1
        print(f"=== {name} done in {time.time() - begin:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
