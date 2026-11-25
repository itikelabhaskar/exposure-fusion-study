"""Shared provenance for the M4 metric-validation scripts (PROTOCOL.md M5 field list)."""

import datetime as dt
import hashlib
import importlib.metadata
import json
import platform
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "m4"


def git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def provenance(runtime, manifest_name: str, extra: dict) -> dict:
    manifest = ROOT / "Evaluation/manifests" / f"{manifest_name}.json"
    packages = ["numpy", "opencv-python-headless", "scipy", "pandas", "scikit-image"]
    return {
        "created": dt.datetime.now().isoformat(timespec="seconds"),
        "git_commit": git("rev-parse", "HEAD"),
        "git_dirty": bool(git("status", "--porcelain")),
        "manifest": manifest_name,
        "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "runtime": runtime.name,
        "runtime_executable": runtime.executable,
        "runtime_version": runtime.version(),
        "cpu": platform.processor(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "packages": {p: importlib.metadata.version(p) for p in packages},
        **extra,
    }


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
