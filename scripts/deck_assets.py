"""Collect the images and numbers the talk uses into results/deck/ (git-ignored).

    uv run python scripts/deck_assets.py

Every image comes from MATLAB runs of the authors' code (results/explore/explorer,
matlab/deck_naive_blend.m) or from the datasets; every number from the result files
(Evaluation/analysis/numbers.json, Evaluation/shake/numbers.json, results/explore/*.json). Writes
results/deck/deck.json (numbers and picked scenes) and JPEG crops next to it.
Project Report/presentation/build_deck.js reads only these files.
"""

import json
import statistics
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "results" / "explore" / "explorer"
OUT = ROOT / "results" / "deck"
METHODS = ("mertens", "spd_baseline", "spd_robust")


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def clean(value):
    """NaN/inf -> None, so the JSON is valid for the deck builder."""
    if isinstance(value, float):
        return value if value == value and abs(value) != float("inf") else None
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    return value


def save(image, name: str, longest: int = 1400) -> str:
    scale = min(1.0, longest / max(image.shape[:2]))
    if scale < 1:
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    OUT.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUT / name), image, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return name


def read(path: Path):
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(path)
    return image


def crop(image, box):
    """box = (x0, y0, x1, y1) as fractions of width/height."""
    h, w = image.shape[:2]
    x0, y0, x1, y1 = box
    return image[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]


def scene_images(dataset: str, scene: str, tag: str, box=None, maps=()) -> dict:
    folder = EXP / dataset / scene
    out = {"inputs": [], "outputs": {}, "scores": {}, "maps": {}}
    info = load(folder / "inputs" / "result.json") or {}
    for i, name in enumerate(info.get("previews", [])):
        out["inputs"].append(save(read(folder / "inputs" / name), f"{tag}_in{i}.jpg", 900))
    for m in METHODS:
        r = load(folder / m / "result.json")
        if not r:
            continue
        image = read(folder / m / "fused.png")
        out["outputs"][m] = save(image, f"{tag}_{m}.jpg")
        if box:
            out["outputs"][m + "_crop"] = save(crop(image, box), f"{tag}_{m}_crop.jpg", 900)
        out["scores"][m] = r.get("scores", {})
        out.setdefault("steps", {})[m] = r.get("steps")
    for method, name in maps:
        path = folder / method / "maps" / name
        if path.exists():
            out["maps"][f"{method}/{name}"] = save(read(path), f"{tag}_{method}_{Path(name).stem}.jpg", 700)
    return out


def main() -> None:
    numbers = load(ROOT / "Evaluation/analysis/numbers.json")
    analysis = load(ROOT / "results/explore/analysis.json") or {}
    crosscheck = load(ROOT / "results/explore/crosscheck.json") or {}
    adaptive = load(ROOT / "results/explore/adaptive.json") or {}
    quick = load(ROOT / "results/explore/sweeps.json") or {}
    full = load(ROOT / "results/explore/sweep_full.json") or {}
    deck = {"numbers": numbers, "analysis": analysis, "adaptive": adaptive,
            "sweep_quick": {k: quick.get(k) for k in ("datasets", "scenes", "metric")},
            "sweep_full": {k: full.get(k) for k in ("datasets", "scenes", "metric")},
            "crosscheck": {d: v.get("summary") for d, v in crosscheck.items()}, "scenes": {},
            # extension: camera shake with moving objects (scripts/analyze_shake.py)
            "shake": load(ROOT / "Evaluation/shake/numbers.json")}
    house = ROOT / "results/deck/house"
    if house.exists():
        deck["house"] = sorted(p.name for p in house.glob("*.png"))
    picks = {
        # tag: (dataset, scene, crop box for zoom, maps to export)
        "arch": ("deghostingiqa", "Arch", (0.05, 0.50, 0.75, 0.95),
                 [("spd_robust", f"consistent_{i:02d}.png") for i in range(5)]
                 + [("spd_robust", f"latent_{i:02d}.jpg") for i in range(5)]
                 + [("mertens", f"weight_{i:02d}.png") for i in range(5)]),
        "building": ("mefb", "building", (0.0, 0.0, 0.5, 0.6),
                     [("spd_robust", "consistent_01.png"), ("spd_robust", "latent_01.jpg"),
                      ("spd_robust", "structure_ok_01.png"), ("spd_robust", "intensity_ok_01.png")]),
        "memorial": ("mefb", "Memorial", (0.0, 0.25, 0.7, 0.75), []),
        "window2": ("mefb", "Window2", (0.1, 0.1, 0.8, 0.7), []),
        "balloons": ("mefb", "Balloons", (0.0, 0.0, 1.0, 0.55), []),
        "sculpture": ("mefb", "sculpture", None, []),
        "prof": ("deghostingiqa", "ProfJeonEigth", None, []),
        "forest": ("deghostingiqa", "Forest", None, []),
        "office": ("deghostingiqa", "Office", None, []),
        "horse": ("deghostingiqa", "Horse", (0.15, 0.0, 0.85, 0.75), []),
        # showcases, picked by eye among each method's winning scenes (see failures.md)
        "show_robust": ("deghostingiqa", "Square", None, []),
        "show_baseline": ("mefb", "TreyRatcliff", None, []),
        "show_mertens": ("mefb", "Museum1", None, []),
    }
    # success cases: largest wins of each method in each dataset (by the dataset's metric)
    for dataset, metric in (("mefb", "mef_ssim"), ("sice", "mef_ssim"), ("deghostingiqa", "mef_ssimd")):
        rows = []
        for folder in sorted((EXP / dataset).glob("*")):
            r = {m: load(folder / m / "result.json") for m in METHODS}
            if all(x and x.get("scores", {}).get(metric) is not None for x in r.values()):
                rows.append((folder.name, {m: r[m]["scores"][metric] for m in METHODS}))
        if not rows:
            continue
        best = {}
        for m in METHODS:
            others = [o for o in METHODS if o != m]
            wins = [x for x in rows if x[1][m] > max(x[1][o] for o in others)]
            if not wins:
                continue
            pick = max(wins, key=lambda x: x[1][m])  # its best result among the scenes it wins
            best[m] = {"scene": pick[0], "scores": pick[1], "wins": len(wins),
                       "margin": pick[1][m] - max(pick[1][o] for o in others)}
        top = max(rows, key=lambda x: x[1]["spd_robust"] if dataset == "deghostingiqa" else statistics.fmean(x[1].values()))
        deck.setdefault("success", {})[dataset] = {"best_margin": best, "highest": {"scene": top[0], "scores": top[1]}}
        for m, b in best.items():
            tag = f"win_{dataset}_{m}"
            if tag not in picks:
                picks[tag] = (dataset, b["scene"], None, [])
        picks[f"top_{dataset}"] = (dataset, top[0], None, [])
    for tag, (dataset, scene, box, maps) in picks.items():
        if not (EXP / dataset / scene / "spd_robust" / "result.json").exists():
            print(f"skip {tag}: {dataset}/{scene} not run yet")
            continue
        deck["scenes"][tag] = {"dataset": dataset, "scene": scene, **scene_images(dataset, scene, tag, box, maps)}
    (OUT / "deck.json").write_text(json.dumps(clean(deck), indent=1, default=str, allow_nan=False), encoding="utf-8")
    print(f"wrote {OUT / 'deck.json'} with {len(deck['scenes'])} scenes")


if __name__ == "__main__":
    main()
