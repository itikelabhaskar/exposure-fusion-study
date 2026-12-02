# ruff: noqa: E501  (LaTeX strings and figure coordinates read better on one line)
"""Pictures for the 25-minute talk (Project Report/presentation/build_talk25.js) -> Project Report/presentation/assets/.

Every picture is an original full-resolution output or input. Crops are cut from the
originals and saved as PNG with no resizing, so zooming in on a slide shows real pixels.

Fused images: results/explore/explorer (authors' MATLAB code) where they exist; the
misalignment and ablation pictures come from those studies' own fused/ folders.
The full-size maps come from the authors' MATLAB code through matlab/explore_batch_full.m
(explore_batch.m without the 520 px previews), one job file per scene:

    matlab -batch "addpath('matlab'); explore_batch_full('jobs.json', 1, 1)"

  Campus, method spd_robust, inputs data/study/deghostingiqa/Campus/0..5.png -> copy
      maps/{consistent,latent}_0*.png and result.json to Project Report/presentation/assets/maps_campus/
  house, method mertens, inputs external/exposure-fusion/house/A..D.jpg -> copy
      maps/{laplacian_0*,residual}.png to Project Report/presentation/assets/maps_house/
  house, method spd_baseline (same inputs), out Project Report/presentation/assets/house_spd
Quality maps (MEF-SSIMd Campus, MEF-SSIM Memorial) -> Project Report/presentation/assets/qmaps/:

    matlab -batch "addpath('matlab'); qmaps_talk25(pwd, 'Project Report/presentation/assets/qmaps')"

Then: uv run python scripts/talk25_figures.py (equations and explanatory figures).

Run:  python3 scripts/talk25_assets.py
"""

from pathlib import Path

from check_provenance import cited_run
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Project Report/presentation/assets"
EXP = ROOT / "results" / "explore" / "explorer"
MIS = cited_run(ROOT, "misalignment") / "fused"


def crop(src: Path, box, name: str, frac: bool = False) -> None:
    image = Image.open(src)
    if frac:
        w, h = image.size
        box = (int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h))
    image.crop(box).save(OUT / name)
    print(name, image.crop(box).size)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    methods = ("mertens", "spd_baseline", "spd_robust")
    for m in methods:
        # Campus: the walkers on the ramp (pixel box on the 1011x648 image)
        crop(
            EXP / "deghostingiqa/Campus" / m / "fused.png",
            (325, 364, 729, 560),
            f"campus_{m}_crop.png",
        )
        # Arch: people under the arch (same box as the first talk)
        crop(
            EXP / "deghostingiqa/Arch" / m / "fused.png",
            (0.05, 0.50, 0.75, 0.95),
            f"arch_{m}_crop.png",
            frac=True,
        )
        # Memorial: robust SPD-MEF's false green in the shadows
        crop(
            EXP / "mefb/Memorial" / m / "fused.png",
            (0.0, 0.25, 0.7, 0.75),
            f"memorial_{m}_crop.png",
            frac=True,
        )
    # WindowTrim: window frame, aligned / 4 px shift / registered with ECC
    for cond, tag in (
        ("raw-none-0-sx", "clean"),
        ("raw-translation-4-s1701", "raw4"),
        ("ecc-translation-4-s1701", "ecc4"),
    ):
        for m in ("mertens", "spd_robust"):
            crop(
                MIS / f"WindowTrim--{cond}--{m}.png",
                (300, 60, 560, 320),
                f"windowtrim_{tag}_{m}_crop.png",
            )


def misalignment_curves() -> dict:
    """Mean MEF-SSIM over the 15 pairs and 3 directions, per arm, method and translation."""
    import csv
    import json
    from collections import defaultdict

    rows = csv.DictReader(open(MIS.parent / "scores.csv"))
    acc = defaultdict(list)
    for r in rows:
        scene, cond, method = r["case"].split("--")
        arm, kind, mag = cond.split("-")[:3]
        if (
            kind in ("translation", "none")
            and arm in ("raw", "ecc", "sift", "control")
            and r["score"]
        ):
            acc[(arm, method, 0.0 if kind == "none" else float(mag))].append(float(r["score"]))
    out = {}
    for (arm, method, mag), v in sorted(acc.items()):
        out.setdefault(f"{method}/{arm}", {})[str(mag)] = sum(v) / len(v)
    (OUT / "numbers.json").write_text(json.dumps({"misalignment_translation": out}, indent=1))
    return out


if __name__ == "__main__":
    main()
    for k, v in misalignment_curves().items():
        print(k, {m: round(x, 4) for m, x in v.items()})
