"""Provenance: what produced a result (the study protocol, PROTOCOL.md section 2)."""

import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PACKAGES = ("numpy", "opencv-python-headless", "scipy", "scikit-image", "pandas", "matplotlib")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


# Paths whose change can change a reported number: code, configs, definitions, MATLAB glue
# and every result-producing script, including the runtime benchmark's validator.
AFFECTING = (
    "Code/",
    "configs/",
    "Evaluation/manifests/",
    "matlab/",
    "scripts/",
    "Evaluation/validation/validate.py",
    "Evaluation/runtime/benchmark.py",
    "Evaluation/runtime/timing_checks.py",
    "pyproject.toml",
    "uv.lock",
)


def git_state() -> dict:
    def git(*args):
        return subprocess.run(
            ["git", "-C", str(REPO), *args], capture_output=True, text=True, check=True
        ).stdout.strip()

    # Dirty means a change, tracked or untracked, where code, configs, definitions, MATLAB
    # glue or the result-producing scripts live. Generated reports, figures and docs are
    # listed but never block: the regeneration command rewrites them between steps, and
    # they cannot change a number.
    status = subprocess.run(
        ["git", "-C", str(REPO), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout  # not stripped: each line starts with a two-character status field
    lines = [line for line in status.splitlines() if line.strip()]
    blocking = [line for line in lines if line[3:].strip('"').startswith(AFFECTING)]
    return {
        "commit": git("rev-parse", "HEAD"),
        "dirty": bool(blocking),
        "untracked_elsewhere": [line[3:] for line in lines if line not in blocking],
    }


def cpu_name() -> str:
    if os.name == "nt":
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"],
            capture_output=True,
            text=True,
        ).stdout.strip()
        if out:
            return out
    return platform.processor() or "unknown"


def environment() -> dict:
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu": cpu_name(),
        "logical_cpus": os.cpu_count(),
        "packages": {p: importlib.metadata.version(p) for p in PACKAGES},
    }


def write_json(path: Path, payload) -> None:
    """Atomic write, so an interrupted run never leaves a half-written record."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=1, default=float) + "\n", encoding="utf-8")
    os.replace(tmp, path)
