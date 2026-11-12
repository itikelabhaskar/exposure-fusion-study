"""Build an offline, self-contained presentation viewer from completed scene runs."""

import json
import re
import shutil
from pathlib import Path

from explore import DATASETS, METHODS, manifest, scene_inputs
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
OUT = RESULTS / "atlas"
TALK = ROOT / "Project Report/presentation/assets"
LABELS = dict(zip(METHODS, ("Mertens", "SPD-MEF baseline", "SPD-MEF robust"), strict=True))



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


def build():
    scenes = []
    report = (ROOT / "Evaluation/shake/REPORT.md").read_text(encoding="utf-8")
    shake = ROOT / re.search(r"Run `(results/shake/[^`]+)`", report)[1] / "fused"
    crops = read(ROOT / "Evaluation/manifests/study_crops.json")
    for dataset, (man, metrics, subset) in DATASETS.items():
        for sc in manifest(man)["scenes"]:
            name = sc["id"]
            folder = RESULTS / "explore/explorer" / dataset / name
            dest = Path("images") / dataset / name
            layers = []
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
            inputs = scene_inputs(sc, subset)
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
            scenes.append(
                {
                    "id": name,
                    "dataset": dataset,
                    "k": len(inputs),
                    "thumb": thumb.as_posix(),
                    "crops": crops[dataset][name],
                    "metric": "MEF-SSIMd" if metrics[0] == "mef_ssimd" else "MEF-SSIM",
                    "views": [main, *talk_views(dataset, name, dest, shake)],
                }
            )
    for source in (ROOT / "scripts/atlas").iterdir():
        shutil.copyfile(source, OUT / source.name)
    font = ROOT / "scripts/dashboard/vendor/inter"
    for name in ("inter-latin-wght-normal.woff2", "LICENSE"):
        shutil.copyfile(font / name, OUT / name)
    (OUT / "scenes.js").write_text(
        "window.SCENES = " + json.dumps(scenes, allow_nan=False) + ";", encoding="utf-8"
    )
    print(f"{len(scenes)} scenes. Open {OUT / 'index.html'}")


if __name__ == "__main__":
    build()
