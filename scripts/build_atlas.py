"""Build an offline, self-contained presentation viewer from completed scene runs."""

import csv
import json
import shutil
from collections import defaultdict
from pathlib import Path

from check_provenance import cited_run
from explore import DATASETS, METHODS, manifest, scene_inputs
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
OUT = RESULTS / "atlas"
TALK = ROOT / "Project Report/presentation/assets"
LABELS = dict(zip(METHODS, ("Mertens", "SPD-MEF baseline", "SPD-MEF robust"), strict=True))
WALKTHROUGH_ASSETS = ROOT / "scripts/dashboard"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def asset(source, dest):
    """Keep original bytes except for lossless repackaging of TIFF for browsers."""
    target = OUT / dest
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.suffix.lower() in {".tif", ".tiff"}:
        target = target.with_suffix(".png")
        with Image.open(source) as im:
            im.save(target)
    else:
        shutil.copyfile(source, target)
    return target.relative_to(OUT).as_posix()


def series(name, caption, items, dest):
    layers = []
    size = None
    for label, source in items:
        with Image.open(source) as im:
            dims = im.size
        if size is not None and dims != size:
            raise ValueError(f"Mismatched comparison geometry in {name}: {source}")
        size = dims
        layers.append({"label": label, "src": asset(source, dest / source.name)})
    return {"name": name, "caption": caption, "size": size, "layers": layers}


def talk_views(dataset, scene, dest, shake):
    key = scene.lower()
    views = []
    if (dataset, key) in {
        ("deghostingiqa", "campus"),
        ("deghostingiqa", "arch"),
        ("mefb", "memorial"),
    }:
        detail = {
            "campus": "Walkers on the ramp",
            "arch": "People under the arch",
            "memorial": "Colour in the shadows",
        }[key]
        views.append(
            series(
                "Talk crop",
                detail + " · original pixels from the MATLAB outputs.",
                [(LABELS[m], TALK / f"{key}_{m}_crop.png") for m in METHODS],
                dest,
            )
        )
    if (dataset, key) in {("deghostingiqa", "campus"), ("mefb", "memorial")}:
        suffix = "ssimd" if key == "campus" else "ssim"
        methods = METHODS if key == "campus" else METHODS[1:]
        views.append(
            series(
                "Quality maps",
                "Official MATLAB metric · brighter pixels indicate "
                "higher local agreement. Maps use the metric’s own sampling grid.",
                [(LABELS[m], TALK / "qmaps" / f"{key}_{suffix}_{m}.png") for m in methods],
                dest,
            )
        )
    if key == "windowtrim" and dataset == "mefb":
        conditions = [("Aligned", "clean"), ("4 px shift", "raw4"), ("ECC registered", "ecc4")]
        views.append(
            series(
                "Registration",
                "Window frame · 4 px translation · seed 1701.",
                [
                    (f"{label} · {LABELS[m]}", TALK / f"windowtrim_{tag}_{m}_crop.png")
                    for m in ("mertens", "spd_robust")
                    for label, tag in conditions
                ],
                dest,
            )
        )
    if dataset == "deghostingiqa" and key in {"campus", "readingman"}:
        conditions = [("Raw", "raw"), ("ECC", "ecc"), ("SIFT", "sift")]
        views.append(
            series(
                "Camera shake",
                "Shake study · 4 px translation · seed 1701. "
                "Compare registration before fusion on the same moving scene.",
                [
                    (
                        f"{label} · {LABELS[m]}",
                        shake / f"{scene}--{arm}-translation-4-s1701--{m}.png",
                    )
                    for m in ("mertens", "spd_robust")
                    for label, arm in conditions
                ],
                dest,
            )
        )
    return views


def ablation_label(setting):
    if setting == "cues-cse":
        return "Default · all cues, full depth"
    kind, *values = setting.split("-")
    if kind == "depth":
        return "1 level · no pyramid" if values == ["1"] else f"{values[0]} levels"
    if kind == "exp":
        return "Exponents " + " / ".join(values)
    cues = {"c": "Contrast", "s": "Saturation", "e": "Well-exposedness"}
    return " + ".join(cues[cue] for cue in values[0])


def ablation_study():
    evaluation = ROOT / "Evaluation/ablation"
    selected = read(ROOT / "Evaluation/manifests/ablation_scenes.json")
    stats = read(ROOT / "Evaluation/analysis/numbers.json")["ablation"]
    run = cited_run(ROOT, "ablation")
    scores = defaultdict(dict)
    with (evaluation / "case-scores.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            scene, setting = row["case"].rsplit("--", 1)
            if row["metric"] != "mef_ssim" or row["target"] != "own" or row["error"]:
                raise ValueError(f"Unexpected ablation score: {row['id']}")
            if setting in scores[scene]:
                raise ValueError(f"Duplicate ablation score: {row['case']}")
            scores[scene][setting] = float(row["score"])
    cohort = {dataset: selected[dataset] for dataset in ("mefb", "sice")}
    if (
        scores.keys() != {name for names in cohort.values() for name in names}
        or sum(len(settings) for settings in scores.values()) != stats["summary"]["jobs_valid"]
    ):
        raise ValueError("Ablation scores do not match the published study")
    for name in ("depth.png", "highlights_by_depth.jpg"):
        asset(evaluation / "figures" / name, Path("ablation") / name)
    for filename in ("case-scores.csv", "REPORT.md"):
        asset(evaluation / filename, Path("ablation") / filename)
    report = OUT / "ablation/REPORT.md"
    report.write_text(
        report.read_text(encoding="utf-8").replace("](figures/", "]("), encoding="utf-8"
    )
    stats["scenes"] = cohort
    for contrasts in stats["contrasts"].values():
        for contrast in contrasts.values():
            contrast["label"] = ablation_label(contrast["label"])
    (OUT / "ablation.js").write_text(
        "window.ABLATION = " + json.dumps(stats, allow_nan=False) + ";", encoding="utf-8"
    )
    scene_scores = {
        (dataset, name): scores[name] for dataset, names in cohort.items() for name in names
    }
    return run, scene_scores


def ablation_view(run, name, scores, dest):
    depths = sorted(
        (key for key in scores if key.startswith("depth-")), key=lambda key: int(key[6:])
    )
    settings = ["cues-cse", *depths, *sorted(scores.keys() - {"cues-cse", *depths})]
    view = series(
        "Mertens ablations",
        "Python Mertens · scored with MATLAB MEF-SSIM",
        [(ablation_label(key), run / "fused" / f"{name}--{key}.png") for key in settings],
        dest / "ablation",
    )
    for key, layer in zip(settings, view["layers"], strict=True):
        layer["score"] = scores[key]
    return view


COUNTS = ("two", "three", "five")


def exposure_study():
    """SICE fusions of 2, 3 or 5 exposures, each scored against all five (CO4)."""
    run = cited_run(ROOT, "exposure")
    scores = defaultdict(dict)
    with (ROOT / "Evaluation/exposure/case-scores.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["target"] != "common":
                continue
            if row["metric"] != "mef_ssim" or row["error"]:
                raise ValueError(f"Unexpected exposure score: {row['id']}")
            scene, selection, method = row["case"].split("--")
            scores[scene][selection, method] = float(row["score"])
    expected = {sc["id"] for sc in manifest("sice_study")["scenes"]}
    if scores.keys() != expected or any(
        (selection, method) not in cases
        for cases in scores.values()
        for selection in COUNTS
        for method in METHODS
    ):
        raise ValueError("Exposure scores do not match the published study")
    means = {
        selection: sum(cases[selection, "mertens"] for cases in scores.values()) / len(scores)
        for selection in COUNTS
    }
    return run, scores, means


def exposure_view(run, sc, scores, means, dest):
    sets = sc["extras"]["exposure_sets"]
    items, keys = [], []
    for method in METHODS:
        for selection in COUNTS:
            shown = [sets["five"].index(i) + 1 for i in sets[selection]]
            which = "" if selection == "five" else " (" + ", ".join(map(str, shown)) + ")"
            items.append(
                (
                    f"{LABELS[method]} · {len(shown)} exposures{which}",
                    run / "fused" / f"{sc['id']}--{selection}--{method}.png",
                )
            )
            keys.append((selection, method))
    view = series(
        "Exposure count",
        "Our Python implementations · MEF-SSIM against all five exposures",
        items,
        dest / "exposures",
    )
    for key, layer in zip(keys, view["layers"], strict=True):
        layer["score"] = scores[key]
    view["title"] = "How many exposures do you need?"
    view["note"] = (
        "Each result fuses 2, 3 or all 5 of this scene’s exposures, and every one is "
        "scored against all five. Detail that only a skipped exposure holds therefore "
        "costs points. Across the 30 SICE scenes, Mertens averages "
        f"{means['two']:.3f} with 2 exposures, {means['three']:.3f} with 3 and "
        f"{means['five']:.3f} with 5."
    )
    return view


def build():
    scenes = []
    shake = cited_run(ROOT, "shake") / "fused"
    ablation, ablation_scores = ablation_study()
    exposure, exposure_scores, exposure_means = exposure_study()
    crops = read(ROOT / "Evaluation/manifests/study_crops.json")
    for dataset, (man, metrics, subset) in DATASETS.items():
        for sc in manifest(man)["scenes"]:
            name = sc["id"]
            folder = RESULTS / "explore/explorer" / dataset / name
            dest = Path("images") / dataset / name
            layers = []
            walkthrough = {}
            size = (sc["width"], sc["height"])
            for method in METHODS:
                record = read(folder / method / "result.json")
                source = folder / method / "fused.png"
                with Image.open(source) as im:
                    if im.size != size or record["id"] != f"{dataset}/{name}/{method}":
                        raise ValueError(f"Image or record mismatch: {source}")
                    if method == "mertens":
                        im.thumbnail((400, 280), Image.Resampling.LANCZOS)
                        thumb = dest / "preview.jpg"
                        (OUT / dest).mkdir(parents=True, exist_ok=True)
                        im.convert("RGB").save(OUT / thumb, quality=87)
                layers.append(
                    {
                        "label": LABELS[method],
                        "score": record["scores"][metrics[0]],
                        "src": asset(source, dest / f"{method}.png"),
                    }
                )
                maps = dest / "maps" / method
                source_maps = folder / method / "maps"
                if source_maps.is_dir():
                    shutil.copytree(source_maps, OUT / maps, dirs_exist_ok=True)
                walkthrough[method] = {
                    "large": layers[-1]["src"],
                    "score": layers[-1]["score"],
                    "diag": record.get("diagnostics"),
                    "steps": record.get("steps"),
                    "maps": maps.as_posix() + "/" if source_maps.is_dir() else None,
                }
            inputs = scene_inputs(sc, subset)
            luma = read(folder / "inputs/result.json")["mean_luma"]
            if len(luma) != len(inputs):
                raise ValueError(f"Input brightness count mismatch: {folder}")
            for i, path in enumerate(inputs, start=1):
                source = ROOT / path
                with Image.open(source) as im:
                    if im.size != size:
                        raise ValueError(f"Input geometry mismatch: {source}")
                layers.append(
                    {
                        "label": f"Exposure {i}",
                        "src": asset(source, dest / f"input-{i}{source.suffix.lower()}"),
                    }
                )
            main = {
                "name": "Full scene",
                "caption": "Authors’ MATLAB implementations · official metric",
                "size": size,
                "layers": layers,
            }
            views = [main, *talk_views(dataset, name, dest, shake)]
            if dataset == "sice":
                counts = exposure_view(exposure, sc, exposure_scores[name], exposure_means, dest)
                if counts["size"] != size:
                    raise ValueError(f"Exposure-count geometry mismatch: {name}")
                views.append(counts)
            if (dataset, name) in ablation_scores:
                views.append(ablation_view(ablation, name, ablation_scores[dataset, name], dest))
            scenes.append(
                {
                    "id": name,
                    "dataset": dataset,
                    "k": len(inputs),
                    "thumb": thumb.as_posix(),
                    "crops": crops[dataset][name],
                    "metric": "MEF-SSIMd" if metrics[0] == "mef_ssimd" else "MEF-SSIM",
                    "inputs": [
                        {"src": layer["src"], "luma": brightness}
                        for layer, brightness in zip(layers[len(METHODS) :], luma, strict=True)
                    ],
                    "out": walkthrough,
                    "views": views,
                }
            )
    for name in ("index.html", "atlas.js", "atlas.css"):
        shutil.copyfile(ROOT / "Website" / name, OUT / name)
    for name in ("math.js", "method-steps.js"):
        shutil.copyfile(WALKTHROUGH_ASSETS / name, OUT / name)
    katex = WALKTHROUGH_ASSETS / "vendor/katex"
    (OUT / "katex").mkdir(exist_ok=True)
    for name in ("katex.min.css", "katex.min.js", "LICENSE"):
        shutil.copyfile(katex / name, OUT / "katex" / name)
    shutil.copytree(katex / "fonts", OUT / "katex/fonts", dirs_exist_ok=True)
    font = WALKTHROUGH_ASSETS / "vendor/inter"
    for name in ("inter-latin-wght-normal.woff2", "LICENSE"):
        shutil.copyfile(font / name, OUT / name)
    (OUT / "scenes.js").write_text(
        "window.SCENES = " + json.dumps(scenes, allow_nan=False) + ";", encoding="utf-8"
    )
    print(f"{len(scenes)} scenes. Open {OUT / 'index.html'}")


if __name__ == "__main__":
    build()
