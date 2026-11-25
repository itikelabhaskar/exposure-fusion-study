"""CO2: validate both implementations on all 100 MEFB pairs (PROTOCOL.md P3).

    uv run python Evaluation/validation/validate.py            # authors' code, compare, report

1. The authors' MATLAB code (matlab/authors_batch.m) runs on every pair: Mertens
   exposure_fusion, unchanged SPD-MEF robust, and the instrumented static baseline.
2. Our implementations run on the same decoded pixels (OpenCV and MATLAB decode all 200
   inputs identically, checked in scripts/prepare_study_inputs.py).
3. Comparisons, all on raw float output with data range 1 (fixed before any output):
   - mertens_author:  ours (author conventions, the runtime's rgb2gray coefficients,
                      unclipped) vs the authors' Mertens.          target >= 40 dB
   - mertens_opencv:  ours (OpenCV conventions, round-1 profile) vs MergeMertens with
                      explicit exponents (1, 1, 1), unclipped.     target >= 40 dB
   - mertens_shipped: both libraries' defaults (ours; OpenCV factory (1, 1, 0)),
                      clipped. Reported only: the defaults differ on purpose.
   - spd_baseline / spd_robust: our port vs the authors' code.     target >= 40 dB
   - published_*:     8-bit outputs vs MEFB's distributed SPD_MEF image (53 are JPEG).
4. Parity is decided per SPD-MEF variant: every pair >= 40 dB means parity; otherwise the
   variant is a partial port and the authors' code generates its study outputs. MEFB's
   images are "consistent with" a profile only if it is closer on >= 90 pairs with a
   median margin >= 1 dB.

Raw per-pair numbers go to results/validation/<commit>/; REPORT.md and the figures are
generated here from them.
"""

import csv
import json
import math
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import scipy.io

from mef.data.io import read_image, sha256_file, write_image
from mef.data.loader import load_stack
from mef.data.manifest import data_root, load_manifest
from mef.experiments.provenance import REPO, environment, git_state, write_json
from mef.fusion import mertens, spd_mef
from mef.fusion.pyramid import default_levels
from mef.fusion.reference import merge_mertens
from mef.metrics.bridge import find_runtime

HERE = Path(__file__).resolve().parent
TARGET_DB = 40.0
# The authors' outputs depend only on the inputs and the pinned author code, so they are
# cached across commits.
AUTHORS = REPO / "results" / "validation" / "authors"
MERTENS_PIN = "03e24695607550dce146ed58e2354a12c843eb99"
SPD_ARCHIVE_SHA256 = "ccb57f824e649bc2f3bb985a5a28aab24c3efc5efb92435c267b4d5dda670359"
AUTHOR_METHODS = ("mertens", "spd_robust", "spd_baseline")
OPENCV_PROFILE = {
    "grayscale_weights": (0.299, 0.587, 0.114),
    "contrast_border": "reflect101",
    "saturation_scale": math.sqrt(3),
    "pyramid_border": "reflect101",
    "expansion": "opencv",
}


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    mse = float(np.mean((np.asarray(a, np.float64) - np.asarray(b, np.float64)) ** 2))
    return math.inf if mse == 0 else 10 * math.log10(1.0 / mse)


def max_abs(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.max(np.abs(np.asarray(a, np.float64) - np.asarray(b, np.float64))))


def eight_bit(image: np.ndarray) -> np.ndarray:
    return np.clip(np.rint(np.asarray(image, np.float64) * 255), 0, 255) / 255


def cache_identity(scene, method: str, matlab_version: str) -> dict:
    """What a cached authors' output depends on: inputs, author code, glue, runtime."""
    glue = ("authors_batch.m", "spd_instrumented.m")
    return {
        "method": method,
        "inputs_sha256": [e.sha256 for e in scene.exposures],
        "glue_sha256": {g: sha256_file(REPO / "matlab" / g) for g in glue},
        "mertens_code": f"github.com/Mericam/exposure-fusion@{MERTENS_PIN}",
        "spd_code_archive_sha256": SPD_ARCHIVE_SHA256,
        "matlab_version": matlab_version,
    }


def run_authors(out: Path, scenes, workers: int = 6) -> None:
    """Run the authors' code where no cached output with the same identity exists."""
    root = data_root()
    runtime = find_runtime("matlab")
    version = runtime.version()
    index_path = AUTHORS / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {}
    jobs, identities = [], {}
    for scene in scenes:
        inputs = "|".join((root / e.path).as_posix() for e in scene.exposures)
        for method in AUTHOR_METHODS:
            key = f"{scene.id}__{method}"
            target = AUTHORS / f"{key}.mat"
            identity = cache_identity(scene, method, version)
            entry = index.get(key, {})
            if (
                target.exists()
                and entry.get("identity") == identity
                and entry.get("mat_sha256") == sha256_file(target)
            ):
                continue
            target.unlink(missing_ok=True)
            identities[key] = identity
            jobs.append([key, method, target.as_posix(), inputs])
    print(f"authors' code: {len(jobs)} jobs to run", flush=True)
    if not jobs:
        return
    with tempfile.TemporaryDirectory() as tmp:
        procs = []
        for w in range(min(workers, len(jobs))):
            path = Path(tmp) / f"jobs{w}.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["id", "method", "out", "inputs"])
                writer.writerows(jobs[w::workers])
            statement = (
                f"addpath('{(REPO / 'matlab').as_posix()}'); authors_batch('{path.as_posix()}');"
            )
            log = out / "logs" / f"authors{w}.log"
            log.parent.mkdir(parents=True, exist_ok=True)
            procs.append(
                (
                    subprocess.Popen(
                        runtime.command(statement), stdout=log.open("w"), stderr=subprocess.STDOUT
                    ),
                    path,
                )
            )
        for proc, _path in procs:
            proc.wait()
        failed = [path for _, path in procs if not Path(f"{path}.done").exists()]
    for key, identity in identities.items():
        target = AUTHORS / f"{key}.mat"
        if target.exists():
            index[key] = {
                "identity": identity,
                "mat_sha256": sha256_file(target),
                "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }
    write_json(index_path, index)
    if failed:
        raise RuntimeError(f"authors' batch failed; see {out / 'logs'}")


def compare_scene(scene_id: str, out: str) -> dict:
    cv2.setNumThreads(1)
    out = Path(out)
    scene = load_manifest("mefb").scene(scene_id)
    stack = load_stack(scene)
    author = {m: scipy.io.loadmat(AUTHORS / f"{scene_id}__{m}.mat") for m in AUTHOR_METHODS}
    coefficients = tuple(float(c) for c in np.ravel(author["mertens"]["coefficients"]))
    row = {"scene": scene_id, "pixels": scene.width * scene.height}
    arrays = {}

    ours = mertens.fuse(stack, grayscale_weights=coefficients, clip=False)
    theirs = author["mertens"]["R"]
    row.update(mertens_author_psnr=psnr(ours, theirs), mertens_author_max=max_abs(ours, theirs))
    arrays["mertens_author"] = np.abs(ours - theirs).max(axis=-1)

    levels = default_levels(stack.shape[1:3], rule="opencv")
    ours_cv = mertens.fuse(stack, levels=levels, clip=False, **OPENCV_PROFILE)
    library = merge_mertens(stack, clip=False)
    row.update(
        mertens_opencv_psnr=psnr(ours_cv, library), mertens_opencv_max=max_abs(ours_cv, library)
    )
    arrays["mertens_opencv"] = np.abs(ours_cv - library).max(axis=-1)

    shipped_ours = mertens.fuse(stack)
    shipped_cv = merge_mertens(stack, exposure_weight=0.0)
    row.update(
        mertens_shipped_psnr=psnr(shipped_ours, shipped_cv),
        mertens_shipped_max=max_abs(shipped_ours, shipped_cv),
    )

    published = read_image(data_root() / scene.extras["fused"]["SPD_MEF"]["path"])
    for variant in ("baseline", "robust"):
        port = spd_mef.fuse(stack, variant=variant)
        reference = author[f"spd_{variant}"]["R"]
        row[f"spd_{variant}_psnr"] = psnr(port, reference)
        row[f"spd_{variant}_max"] = max_abs(port, reference)
        seconds = np.ravel(author[f"spd_{variant}"]["seconds"])[0]
        row[f"spd_{variant}_seconds_authors"] = float(seconds)
        arrays[f"spd_{variant}"] = np.abs(port - reference).max(axis=-1)
        if published.shape == port.shape:
            row[f"published_port_{variant}_psnr"] = psnr(eight_bit(port), published)
            row[f"published_authors_{variant}_psnr"] = psnr(eight_bit(reference), published)
        else:
            row[f"published_port_{variant}_psnr"] = float("nan")
            row[f"published_authors_{variant}_psnr"] = float("nan")
    row["published_format"] = Path(scene.extras["fused"]["SPD_MEF"]["path"]).suffix.lower()
    np.savez_compressed(out / "diffs" / f"{scene_id}.npz", **arrays)
    return row


def explain_opencv(scene_id: str) -> dict:
    """Round-1 diagnostic: OpenCV's traced float32 weights through our pyramids."""
    sys.path.insert(0, str(REPO / "Evaluation" / "m2"))
    from compare_reference import precision_diagnostic

    stack = load_stack(load_manifest("mefb").scene(scene_id))
    details, _ = precision_diagnostic(stack, merge_mertens(stack, clip=False))
    return {
        "traced_psnr": details["independent_pyramids_with_library_arithmetic_weights"]["psnr_db"],
        "false_saturation_pixels": details["pixels_with_float32_saturation_on_achromatic_inputs"],
        "large_weight_differences": details["pixels_with_weight_difference_above_0_01"],
    }


def passes(value: float) -> bool:
    """>= 40 dB; +inf (identical arrays) passes, NaN (an invalid comparison) fails."""
    return not math.isnan(value) and value >= TARGET_DB


def decide(rows: list[dict], expected: set[str]) -> dict:
    scenes = [r["scene"] for r in rows]
    if len(scenes) != len(set(scenes)) or set(scenes) != expected:
        raise SystemExit("validation must cover exactly the 100 MEFB pairs, once each")
    out = {}
    for key in ("mertens_author", "mertens_opencv", "spd_baseline", "spd_robust"):
        values = [r[f"{key}_psnr"] for r in rows]
        below = [r["scene"] for r in rows if not passes(r[f"{key}_psnr"])]
        out[key] = {
            "pairs": len(values),
            "pass": len(values) - len(below),
            "min_db": float(np.nanmin(values)),
            "median_db": float(np.nanmedian(values)),
            "max_abs_worst": max(r[f"{key}_max"] for r in rows),
            "below_target": below,
        }
    for variant in ("baseline", "robust"):
        out[f"spd_{variant}"]["decision"] = (
            "parity" if not out[f"spd_{variant}"]["below_target"] else "partial port: fallback"
        )
    margins = [
        r["published_authors_robust_psnr"] - r["published_authors_baseline_psnr"] for r in rows
    ]
    margins = [m for m in margins if not math.isnan(m)]
    robust_closer = sum(m > 0 for m in margins)
    median = float(np.median(margins))
    if robust_closer >= 90 and median >= 1:
        verdict = "consistent with the robust variant at default settings"
    elif sum(m < 0 for m in margins) >= 90 and median <= -1:
        verdict = "consistent with the baseline variant at default settings"
    else:
        verdict = "undetermined"
    out["published_variant"] = {
        "pairs_compared": len(margins),
        "robust_closer": robust_closer,
        "median_margin_db": median,
        "verdict": verdict,
        "note": "Historical generation settings remain unknown either way.",
    }
    return out


def figures(rows: list[dict], out: Path) -> list[str]:
    """Difference heat maps of the five worst pairs per comparison (1:1 crops, 128 px)."""
    folder = HERE / "figures"
    folder.mkdir(exist_ok=True)
    made = []
    for key in ("mertens_author", "mertens_opencv", "spd_baseline", "spd_robust"):
        worst = sorted(rows, key=lambda r: r[f"{key}_psnr"])[:5]
        tiles = []
        for r in worst:
            diff = np.load(out / "diffs" / f"{r['scene']}.npz")[key]
            y, x = np.unravel_index(np.argmax(diff), diff.shape)
            y0 = int(np.clip(y - 64, 0, max(diff.shape[0] - 128, 0)))
            x0 = int(np.clip(x - 64, 0, max(diff.shape[1] - 128, 0)))
            patch = diff[y0 : y0 + 128, x0 : x0 + 128]
            scale = max(float(diff.max()), 1e-12)
            heat = (
                cv2.applyColorMap(
                    np.uint8(np.clip(patch / scale, 0, 1) * 255), cv2.COLORMAP_INFERNO
                )[:, :, ::-1]
                / 255.0
            )
            tile = np.zeros((128, 128, 3))
            tile[: heat.shape[0], : heat.shape[1]] = heat
            tiles.append(tile)
        write_image(folder / f"worst_{key}.png", np.hstack(tiles).astype(np.float32))
        made.append(f"figures/worst_{key}.png")
    return made


def report(rows: list[dict], decisions: dict, provenance: dict, figs: list[str]) -> None:
    def fmt(v):
        return "inf" if v == math.inf else f"{v:.2f}"

    lines = [
        "# CO2 validation on all 100 MEFB pairs",
        "",
        "Generated by `Evaluation/validation/validate.py`; do not edit by hand.",
        f"Commit `{provenance['git']['commit'][:12]}`, MATLAB `{provenance['matlab_version']}`,",
        f"{provenance['environment']['cpu']}. PSNR uses data range 1 on raw float output",
        "and measures agreement between implementations, not image quality.",
        "",
        "## Summary",
        "",
        "| Comparison | Pairs >= 40 dB | Min dB | Median dB | Worst max abs | Decision |",
        "|---|---|---|---|---|---|",
    ]
    names = {
        "mertens_author": "Mertens: ours vs authors' MATLAB",
        "mertens_opencv": "Mertens: ours (OpenCV conventions) vs MergeMertens",
        "spd_baseline": "SPD-MEF baseline: port vs authors' (instrumented) code",
        "spd_robust": "SPD-MEF robust: port vs authors' unchanged code",
    }
    for key, label in names.items():
        d = decisions[key]
        lines.append(
            f"| {label} | {d['pass']}/{d['pairs']} | {fmt(d['min_db'])} | "
            f"{fmt(d['median_db'])} | {d['max_abs_worst']:.2e} | {d.get('decision', '')} |"
        )
    shipped = [r["mertens_shipped_psnr"] for r in rows]
    pub = decisions["published_variant"]
    lines += [
        "",
        "Library defaults as shipped (ours (1, 1, 1) vs OpenCV factory (1, 1, 0), clipped):",
        f"median {np.median(shipped):.2f} dB, min {min(shipped):.2f} dB. Not a parity test: the",
        "defaults differ on purpose (exposure weight 0, one more pyramid level, borders).",
        "",
        "## Which variant made MEFB's SPD-MEF images?",
        "",
        f"The authors' robust output is closer to MEFB's image on {pub['robust_closer']} of",
        f"{pub['pairs_compared']} pairs (median margin {pub['median_margin_db']:.2f} dB):",
        f"**{pub['verdict']}**. {pub['note']}",
        "",
        "| Profile vs MEFB's image (8-bit, 53 of 100 are JPEG) | Median dB | Min dB |",
        "|---|---|---|",
    ]
    for key, label in (
        ("published_authors_robust", "authors' robust"),
        ("published_authors_baseline", "authors' baseline"),
        ("published_port_robust", "our robust port"),
        ("published_port_baseline", "our baseline port"),
    ):
        values = [r[f"{key}_psnr"] for r in rows if not math.isnan(r[f"{key}_psnr"])]
        lines.append(f"| {label} | {np.median(values):.2f} | {min(values):.2f} |")
    below = {k: v["below_target"] for k, v in decisions.items() if v.get("below_target")}
    lines += ["", "## Pairs below 40 dB", ""]
    if below:
        for key, scenes in below.items():
            lines.append(f"- {names[key]}: {', '.join(scenes)}")
        for scene, d in decisions.get("opencv_dispositions", {}).items():
            lines += [
                "",
                f"**Disposition, {scene}.** Feeding OpenCV's own float32 weight arithmetic "
                "(traced from merge.cpp, as in round 1) into our independent pyramids "
                f"reproduces MergeMertens at {d['traced_psnr']:.1f} dB. The gap is therefore "
                "the library's float32 weight computation, not our pyramids: "
                f"{d['false_saturation_pixels']} pixels with equal RGB channels get a nonzero "
                "float32 saturation, and on such epsilon-dominated pixels that decides the "
                f"weights ({d['large_weight_differences']} pixels differ by > 0.01).",
            ]
    else:
        lines.append("None: every comparison meets the target on every pair.")
    lines += [
        "",
        "## Worst pairs",
        "",
        "Difference heat maps (128 px at 1:1 around the",
        "largest difference, colour scaled to that pair's maximum):",
        "",
    ]
    lines += [f"![{f}]({f})" for f in figs]
    lines += ["", "Per-pair values: `results/validation/<commit>/pairs.csv`.", ""]
    (HERE / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    git = git_state()
    if git["dirty"]:
        raise SystemExit("validation is a reported result: commit first (clean tree)")
    out = REPO / "results" / "validation" / git["commit"][:8]
    (out / "diffs").mkdir(parents=True, exist_ok=True)
    scenes = load_manifest("mefb").scenes
    run_authors(out, scenes)
    with ProcessPoolExecutor(6) as pool:
        rows = list(pool.map(compare_scene, [s.id for s in scenes], [str(out)] * len(scenes)))
    with (out / "pairs.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    decisions = decide(rows, {s.id for s in scenes})
    decisions["opencv_dispositions"] = {
        scene: explain_opencv(scene) for scene in decisions["mertens_opencv"]["below_target"]
    }
    runtime = find_runtime("matlab")
    provenance = {
        "git": git,
        "environment": environment(),
        "matlab_version": runtime.version(),
        "pairs": len(rows),
        "decisions": decisions,
    }
    write_json(out / "provenance.json", provenance)
    report(rows, decisions, provenance, figures(rows, out))
    print(
        json.dumps(
            {
                k: v.get("decision", v.get("verdict", v["pass"] if "pass" in v else ""))
                for k, v in decisions.items()
            }
        )
    )


if __name__ == "__main__":
    sys.exit(main())
