"""Sample-only I/O, input-selected crops and explicit reproduction provenance."""

import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "Evaluation/m3"
OUT = ROOT / "results/m3"
ARCHIVE = "ccb57f824e649bc2f3bb985a5a28aab24c3efc5efb92435c267b4d5dda670359"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_json(path, value):
    def native(item):
        if isinstance(item, np.ndarray):
            return item.tolist()
        if isinstance(item, np.generic):
            return item.item()
        raise TypeError(type(item).__name__)

    path.write_text(
        json.dumps(value, indent=2, default=native, allow_nan=False) + "\n", encoding="utf-8"
    )


def sample():
    """Load PNGs at the reproduction I/O boundary, BGR->RGB exactly once."""
    cv2.setNumThreads(1)
    folders = [
        ROOT / "external/spd-mef/SPD-MEF/test sequence",
        ROOT / "external/MEF-SSIMd/images/Horse",
    ]
    images, files = [], []
    for folder in folders:
        sequence = []
        for path in sorted(folder.glob("*.png")):
            rgb = cv2.cvtColor(cv2.imread(str(path), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
            sequence.append(rgb.astype(np.float32) / 255)
            files.append(
                {
                    "path": path.relative_to(ROOT).as_posix(),
                    "sha256": sha256(path),
                    "width": rgb.shape[1],
                    "height": rgb.shape[0],
                }
            )
        images.append(np.stack(sequence))
    if not np.array_equal(images[0], images[1]):
        raise RuntimeError("sample aliases changed; do not silently deduplicate")
    stack = images[0]
    order = np.argsort(stack.mean(axis=(1, 2, 3), dtype=np.float64), kind="stable")
    stack = stack[order]
    # Input-only temporal-change localisation; no fused image is read.
    gray = stack.mean(axis=-1, dtype=np.float64)
    balanced = np.stack([cv2.equalizeHist(np.round(g * 255).astype(np.uint8)) / 255 for g in gray])
    difference = np.mean(np.abs(balanced - balanced[1]), axis=0)
    difference *= (gray[1] > 0.05) & (gray[1] < 0.95)
    score = cv2.boxFilter(difference, -1, (64, 64), normalize=True)
    choices = []
    for y in range(64, stack.shape[1] - 128, 16):
        for x in range(64, stack.shape[2] - 128, 16):
            choices.append((float(score[y + 32, x + 32]), y, x))
    ordered = sorted(choices, key=lambda a: (-a[0], a[1], a[2]))
    crops = {}
    for _, y, x in ordered:
        if all(abs(x - c["x"]) >= 64 or abs(y - c["y"]) >= 64 for c in crops.values()):
            crops["temporal_change_" + str(len(crops) + 1)] = {
                "x": x,
                "y": y,
                "width": 64,
                "height": 64,
            }
        if len(crops) == 2:
            break
    manifest = {
        "unique_scene_count": 1,
        "source_alias_count": 2,
        "files": files,
        "order_indices_zero_based": order.tolist(),
        "reference_index": 1,
        "shape_KHWC": list(stack.shape),
        "resize": "none; native 1024x690",
        "decoder": "OpenCV PNG BGR->RGB float32 /255",
        "crops": crops,
        "crop_policy": "two nonoverlapping 64px input temporal-change "
        "candidates; equalised-RGB-mean absolute difference from middle, masked "
        "to reference mean (0.05,0.95); 16px grid, 64px interior, row-major ties; "
        "no fused output used; candidates are not manual motion annotations",
    }
    path = HERE / "sample_manifest.json"
    if path.exists() and json.loads(path.read_text()) != manifest:
        raise RuntimeError("frozen sample/crop manifest changed")
    save_json(path, manifest)
    OUT.mkdir(parents=True, exist_ok=True)
    return stack, manifest


def provenance(manifest):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    cpu = platform.processor()
    if os.name == "nt":
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        ) as key:
            cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    sources = [
        ROOT / "Code/mef/fusion/spd_mef.py",
        ROOT / "matlab/m3_reference.m",
        ROOT / "matlab/octave_compat/imhistmatch.m",
    ] + sorted(HERE.glob("*.py"))
    return {
        "created_utc": datetime.now(UTC).isoformat(),
        "git_commit": git("rev-parse", "HEAD"),
        "dirty": bool(git("status", "--porcelain")),
        "manifest": manifest,
        "manifest_sha256": sha256(HERE / "sample_manifest.json"),
        "cpu": cpu,
        "logical_cpus": os.cpu_count(),
        "opencv_threads": cv2.getNumThreads(),
        "python": platform.python_version(),
        "os": platform.platform(),
        "seed": None,
        "packages": {
            n: importlib.metadata.version(n)
            for n in ["numpy", "opencv-python-headless", "scipy", "matplotlib", "scikit-image"]
        },
        "source_sha256": {p.relative_to(ROOT).as_posix(): sha256(p) for p in sources},
        "archive_sha256": ARCHIVE,
        "dynamic_repo_pin": "7ee7ef699f89b3500fac6fd1d0553e01436d0a86",
    }


def stats(a, b):
    if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("finite equally shaped arrays required")
    error = a.astype(np.float64) - b.astype(np.float64)
    mse = float(np.mean(error**2, dtype=np.float64))
    return {
        "max_abs": float(np.abs(error).max()),
        "psnr_db": "inf" if mse == 0 else float(-10 * np.log10(mse)),
        "mse": mse,
        "elements": int(a.size),
    }
