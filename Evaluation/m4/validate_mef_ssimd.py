"""M4 acceptance: does MEF-SSIMd on DeghostingIQA's own fused images track its MOS?

    uv run python Evaluation/m4/validate_mef_ssimd.py [--scenes Horse Arch ...] [--workers N]

Scores every readable fused image (9 methods x 20 scenes, minus manifest-flagged corrupt
files) with the official mef_ms_ssim_d through mef.metrics.bridge, then correlates with
the database MOS: SRCC, KRCC and PLCC over all images, and the mean of per-scene SRCC.
Scenes whose fused images are smaller than the inputs are scored with the inputs
imresize'd to the fused size (manifest notes). Under Octave MEF-SSIMd is approximate
(imhistmatch shim), so the result shows how close Octave gets, not the published value.

Writes results/m4/mef_ssimd_check/{scores.csv,provenance.json} and
Evaluation/m4/MEF_SSIMD_CHECK.md. The comparison figure from Fang et al. 2020 is still to be
read from the paper (Project Report/papers/, not yet acquired).
"""

import argparse
import sys
import time
from pathlib import Path

import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RESULTS, ROOT, provenance, write_json  # noqa: E402

from mef.data.manifest import data_root, load_manifest  # noqa: E402
from mef.metrics import bridge  # noqa: E402

# Fang et al. 2020, Table II (Project Report/papers/Fang_et_al_2020_MEF-SSIMd_Dynamic_Scenes.pdf,
# p. 1134), read from a 300 dpi render: per-sequence SRCC over the 9 methods, as
# (MEF-SSIM, MEF-SSIMd). Keys are our manifest ids; the paper's names differ for
# Corridor (= Readingman, the corridor scene of its Fig. 4), Sculpture, ProfJeon and
# YWFusion. The paper prints an average of 0.730 for MEF-SSIMd; its own column
# averages 0.7316 (and 0.2015 for MEF-SSIM vs printed 0.202). An earlier
# reading of 0.750 here was wrong (rendered page checked 2026-11-11).
PUBLISHED = {
    "Men": (0.500, 0.866),
    "Arch": (0.766, 0.533),
    "Llandudno": (0.566, 0.800),
    "Square": (-0.050, 0.933),
    "Tate3": (-0.033, 0.667),
    "Forest": (0.233, 0.783),
    "Horse": (-0.300, 0.667),
    "Readingman": (0.450, 0.700),
    "Office": (0.433, 0.350),
    "Russ1": (0.366, 0.833),
    "Puppets": (0.066, 0.783),
    "Cliff": (0.616, 0.466),
    "SculptureGarden": (0.150, 0.683),
    "Wroclav": (-0.250, 0.383),
    "ProfJeonEigth": (0.016, 0.867),
    "NoiseCam": (0.416, 0.767),
    "Campus": (-0.150, 0.933),
    "Brunswick": (0.100, 0.883),
    "YWFusionopolis": (-0.116, 0.917),
    "Lady": (0.250, 0.817),
}


def correlations(frame: pd.DataFrame) -> dict:
    srcc = stats.spearmanr(frame["score"], frame["mos"]).statistic
    krcc = stats.kendalltau(frame["score"], frame["mos"]).statistic
    plcc = stats.pearsonr(frame["score"], frame["mos"]).statistic
    per_scene = frame.groupby("scene").apply(
        lambda g: stats.spearmanr(g["score"], g["mos"]).statistic, include_groups=False
    )
    return {
        "images": len(frame),
        "srcc": float(srcc),
        "krcc": float(krcc),
        "plcc": float(plcc),
        "mean_per_scene_srcc": float(per_scene.mean()),
        "per_scene_srcc": {k: float(v) for k, v in per_scene.items()},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenes", nargs="*", default=None)
    parser.add_argument("--workers", type=int, default=None)
    args = parser.parse_args()

    manifest = load_manifest("deghostingiqa")
    scenes = [s for s in manifest.scenes if not args.scenes or s.id in args.scenes]
    root = data_root()
    jobs, mos, skipped = [], {}, []
    for scene in scenes:
        inputs = tuple(root / e.path for e in scene.exposures)
        size = scene.extras["fused_size"]
        resize = None
        if (size["width"], size["height"]) != (scene.width, scene.height):
            resize = (size["height"], size["width"])
        for method, fused in scene.extras["fused"].items():
            job_id = f"{scene.id}__{method}"
            if fused.get("corrupt"):
                skipped.append(job_id)
                continue
            jobs.append(bridge.Job(job_id, root / fused["path"], inputs, resize))
            mos[job_id] = fused["mos"]

    runtime = bridge.find_runtime()
    start = time.perf_counter()
    result = bridge.score(jobs, "mef_ssimd", workers=args.workers, runtime=runtime)
    wall = time.perf_counter() - start
    result["scene"], result["method"] = zip(*(i.split("__") for i in result["id"]), strict=True)
    result["mos"] = result["id"].map(mos)

    out = RESULTS / "mef_ssimd_check"
    out.mkdir(parents=True, exist_ok=True)
    result.to_csv(out / "scores.csv", index=False)
    valid = result.dropna(subset=["score"])
    summary = correlations(valid)
    write_json(
        out / "provenance.json",
        provenance(
            runtime,
            "deghostingiqa",
            {
                "scenes": [s.id for s in scenes],
                "skipped_corrupt": skipped,
                "failed": result.loc[result["score"].isna(), "id"].tolist(),
                "wall_seconds": round(wall, 1),
                "approximate": bool(result["approximate"].any()),
                "correlations": summary,
            },
        ),
    )
    write_report(result, summary, skipped, runtime, wall)
    print({k: v for k, v in summary.items() if k != "per_scene_srcc"})


def write_report(result, summary, skipped, runtime, wall) -> None:
    lines = [
        "# MEF-SSIMd against DeghostingIQA MOS",
        "",
        "Generated by `Evaluation/m4/validate_mef_ssimd.py`; do not edit by hand. Provenance:",
        "`results/m4/mef_ssimd_check/provenance.json`.",
        "",
        f"Runtime: {runtime.name} ({runtime.version()})"
        + (" - APPROXIMATE: Octave imhistmatch shim." if result["approximate"].any() else "."),
        f"{len(result)} images scored, wall {wall / 60:.0f} min; skipped as corrupt: "
        f"{', '.join(skipped) or 'none'}; failed: "
        f"{', '.join(result.loc[result['score'].isna(), 'id']) or 'none'}.",
        "",
        "| Images | SRCC | KRCC | PLCC (no logistic fit) | Mean per-scene SRCC |",
        "|---|---|---|---|---|",
        f"| {summary['images']} | {summary['srcc']:.4f} | {summary['krcc']:.4f} | "
        f"{summary['plcc']:.4f} | {summary['mean_per_scene_srcc']:.4f} |",
        "",
        "Published (Fang et al. 2020, Table II): mean per-scene SRCC 0.7316 from the "
        "per-sequence column (the paper prints 0.730). Wroclav has 8 methods here, not 9 "
        "(one fused image is corrupt in the distributed database).",
        "",
        "| Scene | Ours | Published MEF-SSIMd | Diff |",
        "|---|---|---|---|",
        *[
            f"| {k} | {v:.3f} | {PUBLISHED[k][1]:.3f} | {v - PUBLISHED[k][1]:+.3f} |"
            for k, v in summary["per_scene_srcc"].items()
        ],
    ]
    common = [k for k in summary["per_scene_srcc"] if k in PUBLISHED]
    if common:
        published_mean = sum(PUBLISHED[k][1] for k in common) / len(common)
        lines.insert(
            11, f"Published mean over the same {len(common)} scenes: {published_mean:.4f}."
        )
    (ROOT / "Evaluation/m4/MEF_SSIMD_CHECK.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
