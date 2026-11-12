"""Analyse the camera-shake extension study (Project Report/analysis/shake.md).

    uv run python scripts/analyze_shake.py                 # latest complete run
    uv run python scripts/analyze_shake.py --run results/shake/<run>   # e.g. the pilot

Writes Evaluation/shake/REPORT.md, Evaluation/shake/numbers.json and figures under
Evaluation/shake/figures/. Statistics reuse the CO studies' helpers (PROTOCOL.md D8). The numbers
stay out of Evaluation/analysis/numbers.json: this is an extension, not a proposal outcome.
"""

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("analyze", ROOT / "Evaluation" / "analysis" / "analyze.py")
an = importlib.util.module_from_spec(spec)
sys.modules["analyze"] = an
spec.loader.exec_module(an)
plt = an.plt

STUDY = "shake"
METHODS = ("mertens", "spd_robust")
ARMS = ("raw", "ecc", "sift")
ARM_LABEL = {"raw": "raw (no registration)", "ecc": "ECC registration", "sift": "SIFT registration"}


def condition_table(frame: pd.DataFrame) -> pd.DataFrame:
    c = "condition."
    frame = frame.copy()
    frame["cond"] = np.where(
        frame[f"{c}kind"] == "none",
        np.where(frame[f"{c}arm"] == "raw", "clean", "zero"),
        frame[f"{c}kind"].str[0] + frame[f"{c}magnitude"].map("{:g}".format),
    )
    frame["arm"] = frame[f"{c}arm"]
    return frame


def series(frame, method, arm, cond) -> pd.Series:
    part = frame[(frame["method"] == method) & (frame["cond"] == cond)]
    if cond != "clean":
        part = part[part["arm"] == arm]
    return part.set_index("scene")["score_clean"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path)
    args = parser.parse_args()
    run = (ROOT / args.run) if args.run else an.latest_run(STUDY)
    if run is None:
        raise SystemExit("no complete shake run")
    frame, summary = an.load_run(run)
    frame = condition_table(frame)
    scenes = sorted(frame["scene"].unique())
    conds = ["clean", "zero", "t1", "t2", "t4", "r0.5"]
    cond_label = {
        "clean": "Clean (no shake)",
        "zero": "No shake, registered",
        "t1": "1 px",
        "t2": "2 px",
        "t4": "4 px",
        "r0.5": "0.5°",
    }

    # --- mean table --------------------------------------------------------------
    means = {}
    lines = [
        "## In plain words",
        "",
        "Each of the 20 DeghostingIQA scenes (moving people and objects, still camera) gets a "
        "simulated camera shake: every exposure except the fixed one is moved by a seeded "
        "shift or rotation (CO5's code). Each shaken bracket is fused as is (raw) and after "
        "registering every exposure to the fixed one (ECC or SIFT); every output is scored "
        "with MEF-SSIMd against the unshaken inputs, 24 px border excluded. Design fixed "
        "before any result: `Project Report/analysis/shake.md`.",
        "",
        an.counts_line(summary),
        "",
        "## MEF-SSIMd (mean over scenes)",
        "",
        "| Method | Arm | " + " | ".join(cond_label[c] for c in conds) + " |",
        "|---|---|" + "---|" * len(conds),
    ]
    for m in METHODS:
        for arm in ARMS:
            row = []
            for cond in conds:
                if cond == "clean":
                    s = series(frame, m, arm, "clean")
                else:
                    s = series(frame, m, arm, cond)
                means[f"{m}.{arm}.{cond}"] = an.describe(s)
                row.append(f"{s.mean():.4f}" if len(s) else "—")
            lines.append(f"| {an.STYLE[m][0]} | {arm} | " + " | ".join(row) + " |")
    lines += [
        "",
        "The clean column repeats on every row: it is one fusion per method and scene.",
        "",
    ]

    # --- contrasts -----------------------------------------------------------------
    R, M = "spd_robust", "mertens"
    primary = [
        ("Robust: ECC - raw at 4 px", series(frame, R, "ecc", "t4"), series(frame, R, "raw", "t4")),
        (
            "Robust: ECC 4 px - clean",
            series(frame, R, "ecc", "t4"),
            series(frame, R, "raw", "clean"),
        ),
        (
            "Robust - Mertens, ECC 4 px",
            series(frame, R, "ecc", "t4"),
            series(frame, M, "ecc", "t4"),
        ),
        (
            "Robust - Mertens, raw 4 px",
            series(frame, R, "raw", "t4"),
            series(frame, M, "raw", "t4"),
        ),
        (
            "Robust: ECC no shake - clean",
            series(frame, R, "ecc", "zero"),
            series(frame, R, "raw", "clean"),
        ),
    ]
    secondary = [
        (
            "Robust: SIFT - raw at 4 px",
            series(frame, R, "sift", "t4"),
            series(frame, R, "raw", "t4"),
        ),
        (
            "Robust: SIFT 4 px - clean",
            series(frame, R, "sift", "t4"),
            series(frame, R, "raw", "clean"),
        ),
        (
            "Robust - Mertens, SIFT 4 px",
            series(frame, R, "sift", "t4"),
            series(frame, M, "sift", "t4"),
        ),
        (
            "Robust: SIFT no shake - clean",
            series(frame, R, "sift", "zero"),
            series(frame, R, "raw", "clean"),
        ),
        (
            "Mertens: ECC - raw at 4 px",
            series(frame, M, "ecc", "t4"),
            series(frame, M, "raw", "t4"),
        ),
        (
            "Mertens: ECC 4 px - clean",
            series(frame, M, "ecc", "t4"),
            series(frame, M, "raw", "clean"),
        ),
        (
            "Mertens: ECC no shake - clean",
            series(frame, M, "ecc", "zero"),
            series(frame, M, "raw", "clean"),
        ),
        (
            "Robust - Mertens, clean",
            series(frame, R, "raw", "clean"),
            series(frame, M, "raw", "clean"),
        ),
        (
            "Robust: raw 4 px - clean",
            series(frame, R, "raw", "t4"),
            series(frame, R, "raw", "clean"),
        ),
        (
            "Mertens: raw 4 px - clean",
            series(frame, M, "raw", "t4"),
            series(frame, M, "raw", "clean"),
        ),
        (
            "Robust: ECC - raw at 0.5°",
            series(frame, R, "ecc", "r0.5"),
            series(frame, R, "raw", "r0.5"),
        ),
        (
            "Robust - Mertens, ECC 0.5°",
            series(frame, R, "ecc", "r0.5"),
            series(frame, M, "ecc", "r0.5"),
        ),
    ]
    stats_p = [(label, an.paired(a, b, scenes)) for label, a, b in primary]
    stats_s = [(label, an.paired(a, b, scenes)) for label, a, b in secondary]
    lines += ["## Primary contrasts (fixed in advance, 20 scenes)", ""]
    lines += an.contrast_table(stats_p, "scenes") + [""]
    lines += ["## Secondary contrasts", ""]
    lines += an.contrast_table(stats_s, "scenes") + [""]

    # --- registration ---------------------------------------------------------------
    lines += [
        "## Registration",
        "",
        "Per moved exposure: did the estimate converge, and how far is it from the true "
        "correction (mean endpoint error on a 5×5 interior grid, px)? With no shake the true "
        "correction is the identity, so any error there is caused by the moving objects.",
        "",
        "| Arm | Shake | Exposures | Not converged | Mean error | Median | Max | > 1 px |",
        "|---|---|---|---|---|---|---|---|",
    ]
    reg_rows = {}
    seen = frame[frame["method"] == M]  # registration is shared by both methods
    for arm in ("ecc", "sift"):
        for cond in ("zero", "t1", "t2", "t4", "r0.5"):
            part = seen[(seen["arm"] == arm) & (seen["cond"] == cond)]
            errors, failed = [], 0
            for _, rec in part.iterrows():
                # json_normalize flattens registration_per_exposure.<i>.<field>
                prefix = "registration_per_exposure."
                exposures = sorted(
                    {
                        k.split(".")[1]
                        for k in rec.index
                        if k.startswith(prefix)
                        and k.endswith(".converged")
                        and isinstance(rec[k], (bool, np.bool_))
                    }
                )
                if exposures:
                    items = [
                        {
                            "converged": rec.get(f"{prefix}{i}.converged"),
                            "endpoint_error_px": rec.get(f"{prefix}{i}.endpoint_error_px"),
                        }
                        for i in exposures
                    ]
                else:  # one moved exposure (or a record from before the per-exposure field)
                    items = [
                        {
                            "converged": rec.get("registration.converged"),
                            "endpoint_error_px": rec.get("registration.endpoint_error_px"),
                        }
                    ]
                for ev in items:
                    if not ev.get("converged"):
                        failed += 1
                    errors.append(float(ev.get("endpoint_error_px", np.nan)))
            e = np.array(errors, float)
            reg_rows[f"{arm}.{cond}"] = {
                "exposures": int(len(e)),
                "not_converged": failed,
                "mean": float(np.nanmean(e)),
                "median": float(np.nanmedian(e)),
                "max": float(np.nanmax(e)),
                "over_1px": int((e > 1).sum()),
            }
            r = reg_rows[f"{arm}.{cond}"]
            lines.append(
                f"| {arm} | {cond_label[cond]} | {r['exposures']} | {r['not_converged']} | "
                f"{r['mean']:.3f} | {r['median']:.3f} | {r['max']:.2f} | {r['over_1px']} |"
            )
    lines.append("")

    # --- per-scene table (robust) ---------------------------------------------------
    cols = [
        ("clean", "raw", "clean"),
        ("raw 4 px", "raw", "t4"),
        ("ECC 4 px", "ecc", "t4"),
        ("SIFT 4 px", "sift", "t4"),
        ("ECC no shake", "ecc", "zero"),
    ]
    lines += [
        "## Per scene, robust SPD-MEF (and Mertens clean for context)",
        "",
        "| Scene | Exposures | Mertens clean | "
        + " | ".join(c[0] for c in cols)
        + " | Mertens ECC 4 px |",
        "|---|---|---|" + "---|" * len(cols) + "---|",
    ]
    per_scene = {}
    for s in scenes:
        vals = [series(frame, R, arm, cond).get(s, np.nan) for _, arm, cond in cols]
        mc = series(frame, M, "raw", "clean").get(s, np.nan)
        me = series(frame, M, "ecc", "t4").get(s, np.nan)
        inputs = sorted((run / "inputs" / s).glob("*.png"))
        k = len(inputs)
        per_scene[s] = {
            "k": k,
            "mertens_clean": mc,
            "mertens_ecc_t4": me,
            **{c[0]: v for c, v in zip(cols, vals, strict=True)},
        }
        lines.append(
            f"| {s} | {k} | {mc:.4f} | " + " | ".join(f"{v:.4f}" for v in vals) + f" | {me:.4f} |"
        )
    lines.append("")

    # --- figures ---------------------------------------------------------------------
    fig, axes = plt.subplots(1, 3, figsize=(9.5, 3.2), sharey=True, layout="constrained")
    for ax, arm in zip(axes, ARMS, strict=True):
        for m in METHODS:
            label, colour, marker = an.STYLE[m]
            xs = [0, 1, 2, 4]
            ys, es = [], []
            for x in xs:
                s = series(
                    frame,
                    m,
                    arm,
                    "clean" if x == 0 and arm == "raw" else ("zero" if x == 0 else f"t{x}"),
                )
                ys.append(s.mean())
                es.append(s.std(ddof=1))
            ax.errorbar(
                xs,
                ys,
                yerr=es,
                color=colour,
                marker=marker,
                markersize=4,
                capsize=2,
                linewidth=1.5,
                label=label,
            )
            r = series(frame, m, arm, "r0.5")
            ax.plot(
                [4.6],
                [r.mean()],
                marker=marker,
                color=colour,
                linestyle="none",
                markersize=6,
                markerfacecolor="none",
            )
        ax.set_title(ARM_LABEL[arm])
        ax.set_xticks([0, 1, 2, 4, 4.6], ["0", "1", "2", "4", "0.5°"])
        ax.set_xlabel("shake (px; hollow = 0.5° rotation)")
    axes[0].set_ylabel("MEF-SSIMd vs unshaken inputs")
    axes[0].legend(loc="lower left")
    curves = an.save_figure(fig, STUDY, "curves.png")

    # crops: the scene where raw shake hurts robust SPD-MEF most, pre-chosen motion crop
    drop = (series(frame, R, "raw", "clean") - series(frame, R, "raw", "t4")).dropna()
    worst = drop.idxmax()
    crops = json.loads((ROOT / "Evaluation/manifests" / "study_crops.json").read_text(encoding="utf-8"))[
        "deghostingiqa"
    ][worst]
    margin = 24
    box = None
    for kind in ("motion", "edges", "texture"):
        c = crops.get(kind)
        if c and c["y"] - margin >= 0 and c["x"] - margin >= 0:
            box = {"y": c["y"] - margin, "x": c["x"] - margin, "size": c["size"]}
            crop_kind = kind
            break
    rows = []
    for title, arm, cond in (
        ("clean", "raw", "none-0-sx"),
        ("raw, 4 px", "raw", "translation-4-s1701"),
        ("ECC, 4 px", "ecc", "translation-4-s1701"),
        ("SIFT, 4 px", "sift", "translation-4-s1701"),
    ):
        tiles = []
        for m in METHODS:
            case = f"{worst}--{arm}-{cond}--{m}"
            image = an.fused(frame, case)
            tiles.append((m, an.crop(image, box)))
        rows.append((title, tiles))
    gallery = an.gallery(STUDY, "crops.jpg", rows)

    lines += [
        "## Figures",
        "",
        f"![curves]({curves})",
        "",
        "Mean ± SD over the 20 scenes. Left: raw; middle and right: registered. At zero the "
        "raw panel shows the clean fusion and the registered panels show registration on "
        "the unshaken bracket.",
        "",
        f"![crops]({gallery})",
        "",
        f"`{worst}` (largest raw 4 px loss for robust SPD-MEF, {drop.max():.4f}), pre-chosen "
        f"{crop_kind} crop at 1:1 (`Evaluation/manifests/study_crops.json`, shifted by the 24 px margin). "
        "Rows: clean, raw 4 px, ECC 4 px, SIFT 4 px; left Mertens, right robust SPD-MEF. "
        f"(The {crop_kind} crop is used when the moving-object crop lies inside the margin.)",
        "",
    ]

    folder = ROOT / "Evaluation" / STUDY
    folder.mkdir(parents=True, exist_ok=True)
    header = [
        "# Extension: camera shake with moving objects",
        "",
        "Generated by `scripts/analyze_shake.py`; do not edit.",
        "",
    ]
    (folder / "REPORT.md").write_text("\n".join(header + lines) + "\n", encoding="utf-8")
    numbers = {
        "run": summary["run"],
        "commit": summary["commit"],
        "counts": {
            k: summary[k] for k in ("cases_expected", "cases_ok", "jobs_expected", "jobs_valid")
        },
        "means": means,
        "primary": an.slugged(stats_p),
        "secondary": an.slugged(stats_s),
        "registration": reg_rows,
        "per_scene": per_scene,
        "worst_raw_scene": worst,
    }
    (folder / "numbers.json").write_text(
        json.dumps(numbers, indent=1, default=float) + "\n", encoding="utf-8"
    )
    print(f"wrote {folder / 'REPORT.md'}")


if __name__ == "__main__":
    main()
