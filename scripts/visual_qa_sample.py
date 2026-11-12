"""The retrospective visual-QA sample (PROTOCOL.md section 2, "Visual"; review 3, finding 8).

    uv run python scripts/visual_qa_sample.py

Chosen after the results existed, by a fixed rule stated here, so it is a retrospective
check, not a prospectively frozen selection. For each study, from the run its report
cites:
- scene extremes: for every method (ablation: the default and depth 1), the scene with
  the lowest and the scene with the highest mean score over that scene's cases;
- case extremes: for every method (ablation: each setting family, depth, cues and
  exponents), the single lowest- and highest-scoring case, over every condition;
- a random sample: three further scenes, numpy default_rng(0) over the sorted remainder;
- failures: every case that did not produce an image.
Scene rows show the scene's contact sheet (results/visual/<study>/<scene>.jpg); case rows
show that case's image beside the other methods' images for the same condition (ablation:
beside the default). They are stacked, one labelled row each, into
results/visual/qa/<study>.jpg and <study>_cases.jpg, which are opened and inspected; the
observations go into Evaluation/project/VISUAL_QA.md. Writes Evaluation/project/VISUAL_QA_SAMPLE.md.
`check()` confirms that file is current and that VISUAL_QA.md names every sampled item.
"""

import csv
import json
import math
import re
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Code"))

from mef.data.io import read_image, write_image  # noqa: E402

STUDIES = ("static", "misalignment", "dynamic", "exposure", "ablation")
METHODS = ("mertens", "spd_baseline", "spd_robust")
FAMILIES = ("depth", "cues", "exp")  # ablation setting families
RANDOM = 3
WIDTH = 960
SAMPLE = ROOT / "Evaluation" / "project" / "VISUAL_QA_SAMPLE.md"
LOG = ROOT / "Evaluation" / "project" / "VISUAL_QA.md"


def cited_run(study: str) -> Path:
    text = (ROOT / "Evaluation" / study / "REPORT.md").read_text(encoding="utf-8")
    return ROOT / re.search(r"Run `(results/[^`]+)`", text).group(1)


def valid_scores(run: Path) -> list[tuple[str, float]]:
    """(case id, score) of every valid score row, in file order."""
    out = []
    with (run / "scores.csv").open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            try:
                score = float(row["score"])
            except ValueError:
                continue
            if not row["error"] and math.isfinite(score):
                out.append((row["case"], score))
    return out


def key_of(study: str, case_id: str) -> str:
    """The method (ablation: the setting) a case belongs to."""
    rest = case_id.split("--", 1)[1]
    return rest if study == "ablation" else rest.split("--")[-1]


def select(study: str) -> dict:
    run = cited_run(study)
    rows = valid_scores(run)
    means = {}
    for case_id, score in rows:
        scene = case_id.split("--", 1)[0]
        means.setdefault(key_of(study, case_id), {}).setdefault(scene, []).append(score)
    means = {k: {s: float(np.mean(v)) for s, v in d.items()} for k, d in means.items()}
    keys = ("cues-cse", "depth-1") if study == "ablation" else METHODS
    scenes = {}
    for key in keys:
        by_scene = means[key]
        for label, scene in (
            (f"lowest {key}", min(by_scene, key=by_scene.get)),
            (f"highest {key}", max(by_scene, key=by_scene.get)),
        ):
            scenes.setdefault(scene, []).append(f"{label} ({by_scene[scene]:.4f})")
    rest = sorted(set(means[keys[0]]) - set(scenes))
    for i in sorted(np.random.default_rng(0).choice(len(rest), RANDOM, replace=False)):
        scenes.setdefault(rest[i], []).append("random (seed 0)")
    cases = {}
    groups = FAMILIES if study == "ablation" else METHODS
    for group in groups:
        if study == "ablation":
            pool = [(c, s) for c, s in rows if key_of(study, c).startswith(f"{group}-")]
        else:
            pool = [(c, s) for c, s in rows if key_of(study, c) == group]
        for label, (case_id, score) in (
            (f"lowest {group} case", min(pool, key=lambda r: r[1])),
            (f"highest {group} case", max(pool, key=lambda r: r[1])),
        ):
            cases.setdefault(case_id, []).append(f"{label} ({score:.4f})")
    failures = []
    for path in sorted((run / "cases").glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["status"] != "ok":
            # the error type and file name only: the full message holds a local path
            error = record.get("error", "")
            name = re.findall(r"[\\/]([^\\/']+)'\)$", error)
            failures.append(f"{record['id']}: {error.split('(')[0]} ({', '.join(name)})")
    return {
        "run": run,
        "scenes": [(s, "; ".join(r)) for s, r in scenes.items()],
        "cases": [(c, "; ".join(r)) for c, r in cases.items()],
        "failures": failures,
    }


def render(selections: dict) -> str:
    lines = [
        "# Visual QA sample (retrospective)",
        "",
        "Generated by `scripts/visual_qa_sample.py`; do not edit. Chosen after the results "
        "existed, by the rule in that script's docstring: per study, the lowest- and "
        "highest-scoring scene and case for every method (ablation: scenes for the default "
        "and depth 1, cases per setting family), three random scenes (seed 0), and every "
        "failed case. What was seen is recorded in `VISUAL_QA.md`.",
        "",
    ]
    for study, sel in selections.items():
        lines += [
            f"## {study}",
            "",
            f"Montages: `results/visual/qa/{study}.jpg` (scenes), "
            f"`results/visual/qa/{study}_cases.jpg` (cases)",
            "",
        ]
        lines += [f"- scene `{scene}`: {reason}" for scene, reason in sel["scenes"]]
        lines += [f"- case `{case}`: {reason}" for case, reason in sel["cases"]]
        lines += [f"- failed case `{f}`" for f in sel["failures"]] or ["- no failed cases"]
        lines.append("")
    return "\n".join(lines)


def check() -> list[str]:
    """The committed sample is the one the rule gives now, and the log names every item."""
    selections = {study: select(study) for study in STUDIES}
    problems = []
    if not SAMPLE.exists() or SAMPLE.read_text(encoding="utf-8") != render(selections):
        problems.append("VISUAL_QA_SAMPLE.md is not the current sample")
    log = LOG.read_text(encoding="utf-8") if LOG.exists() else ""
    for study, sel in selections.items():
        for item, _ in sel["scenes"] + sel["cases"]:
            if item not in log:
                problems.append(f"{study}: {item} not described in VISUAL_QA.md")
    return problems


def thumb(path: Path, height: int = 150) -> np.ndarray:
    image = read_image(path)
    h, w = image.shape[:2]
    size = (max(1, round(w * height / h)), height)
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA).astype(np.float32)


def montage(path: Path, rows: list[tuple[str, np.ndarray]]) -> None:
    tiles = []
    for label, image in rows:
        h, w = image.shape[:2]
        if w > WIDTH:
            size = (WIDTH, max(1, round(h * WIDTH / w)))
            image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
        image = np.pad(image, ((0, 0), (0, WIDTH - image.shape[1]), (0, 0)), constant_values=1)
        band = np.ones((18, WIDTH, 3), np.float32)
        cv2.putText(band, label, (3, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0.1,) * 3, 1)
        tiles += [band, image.astype(np.float32), np.ones((6, WIDTH, 3), np.float32)]
    path.parent.mkdir(parents=True, exist_ok=True)
    write_image(path, np.vstack(tiles))


def case_row(study: str, run: Path, case_id: str) -> np.ndarray:
    """The case's image beside its comparators: other methods (ablation: the default)."""
    prefix = case_id.rsplit("--", 1)[0]
    if study == "ablation":
        ids = [case_id, f"{case_id.split('--', 1)[0]}--cues-cse"]
    else:
        ids = [f"{prefix}--{m}" for m in METHODS]
    images = []
    for i in ids:
        record = json.loads((run / "cases" / f"{i}.json").read_text(encoding="utf-8"))
        images.append(thumb(ROOT / record["fused"]))
    return np.hstack([np.pad(t, ((0, 0), (0, 4), (0, 0)), constant_values=1) for t in images])


def main() -> None:
    selections = {study: select(study) for study in STUDIES}
    for study, sel in selections.items():
        scene_rows = [
            (f"{s}: {r}", read_image(ROOT / "results" / "visual" / study / f"{s}.jpg"))
            for s, r in sel["scenes"]
        ]
        montage(ROOT / "results" / "visual" / "qa" / f"{study}.jpg", scene_rows)
        case_rows = [(f"{c}: {r}", case_row(study, sel["run"], c)) for c, r in sel["cases"]]
        montage(ROOT / "results" / "visual" / "qa" / f"{study}_cases.jpg", case_rows)
    text = render(selections)
    SAMPLE.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
