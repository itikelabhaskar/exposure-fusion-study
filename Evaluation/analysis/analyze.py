"""Turn the study runs into tables, statistics, figures and report numbers.

    uv run python Evaluation/analysis/analyze.py

For each study it takes the newest complete, clean run under results/<study>/ (never an
audit or dirty run), and writes Evaluation/<study>/REPORT.md, its CSV tables and figures, and
the shared Evaluation/analysis/numbers.json that the LaTeX report reads. Everything here is
generated: never edit the outputs by hand.

Statistics follow PROTOCOL.md D8: per-scene paired differences, mean and sample SD, a
two-sided Wilcoxon signed-rank test, a bootstrap 95% CI of the mean difference (10,000
resamples, seed 0, percentile), and win/tie/loss with |difference| < 1e-4 as a tie.
Failed cases are counted, never imputed. Diagnostics are described, never ranked.
"""

import json
import math
import re
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import scipy.io  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from scipy.stats import spearmanr, wilcoxon  # noqa: E402

from mef.data.io import read_image, write_image  # noqa: E402
from mef.data.loader import load_stack  # noqa: E402
from mef.data.manifest import data_root, load_manifest  # noqa: E402
from mef.fusion import spd_mef  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"
NUMBERS = ROOT / "Evaluation" / "analysis" / "numbers.json"
TIE = 1e-4
# Reference categorical palette (dataviz skill), fixed order; markers are a second channel.
STYLE = {
    "mertens": ("Mertens", "#2a78d6", "o"),
    "spd_baseline": ("SPD-MEF baseline", "#eb6834", "s"),
    "spd_robust": ("SPD-MEF robust", "#1baf7a", "^"),
}
METHODS = tuple(STYLE)
LEARNED = {"Deepfuse", "FusionDN", "IFCNN", "MEF-GAN", "MEFCNN", "MEFNet", "PMGI", "U2Fusion"}

plt.rcParams.update(
    {
        "figure.facecolor": "#fcfcfb",
        "axes.facecolor": "#fcfcfb",
        "axes.edgecolor": "#52514e",
        "axes.labelcolor": "#0b0b0b",
        "text.color": "#0b0b0b",
        "xtick.color": "#52514e",
        "ytick.color": "#52514e",
        "axes.grid": True,
        "grid.color": "#e4e3df",
        "grid.linewidth": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.size": 9,
        "legend.frameon": False,
        "lines.linewidth": 2,
        "savefig.dpi": 150,
        "savefig.bbox": "tight",
    }
)


# --- loading -----------------------------------------------------------------------


def latest_run(kind: str) -> Path | None:
    folder = RESULTS / kind
    runs = []
    for run in folder.glob("*") if folder.exists() else []:
        if "dirty" in run.name or "audit" in run.name or not (run / "summary.json").exists():
            continue
        if json.loads((run / "summary.json").read_text())["complete"]:
            runs.append(run)
    return max(runs, key=lambda r: (r / "summary.json").stat().st_mtime) if runs else None


def load_run(run: Path) -> tuple[pd.DataFrame, dict]:
    """One row per case, with one score column per metric target (score_<target>)."""
    records = [json.loads(p.read_text(encoding="utf-8")) for p in (run / "cases").glob("*.json")]
    frame = pd.json_normalize(records, sep=".")
    scores = pd.read_csv(run / "scores.csv")
    for target, part in scores.groupby("target"):
        frame = frame.merge(
            part[["case", "score"]].rename(columns={"case": "id", "score": f"score_{target}"}),
            on="id",
            how="left",
        )
    summary = json.loads((run / "summary.json").read_text())
    provenance = json.loads((run / "provenance.json").read_text())
    summary["run"] = run.relative_to(ROOT).as_posix()
    summary["commit"] = provenance["git"]["commit"][:12]
    return frame, summary


# --- statistics (PROTOCOL.md D8) -------------------------------------------------------


def paired(a: pd.Series, b: pd.Series, expected=None) -> dict:
    """Statistics of a - b over the units both have; the expected units are counted too.

    Without `expected`, the union of both series' units is the expected set, so a unit
    missing or failed (NaN) on either side is reported as missing, never silently dropped.
    """
    units = set(expected) if expected is not None else set(a.index) | set(b.index)
    joined = pd.concat([a, b], axis=1, keys=["a", "b"]).dropna()
    d = (joined["a"] - joined["b"]).to_numpy()
    n = len(d)
    base = {"n": n, "expected": len(units), "missing": len(units) - n}
    if n < 2:  # too few paired units: report what exists, never crash
        nan = float("nan")
        return {
            **base,
            "mean_a": nan,
            "mean_b": nan,
            "mean_diff": nan,
            "sd_diff": nan,
            "ci_low": nan,
            "ci_high": nan,
            "wilcoxon_p": nan,
            "wins": 0,
            "ties": 0,
            "losses": 0,
        }
    rng = np.random.default_rng(0)
    boots = rng.choice(d, (10_000, n)).mean(axis=1)
    nonzero = d[np.abs(d) > 0]
    p = float(wilcoxon(nonzero).pvalue) if len(nonzero) >= 2 else float("nan")
    return {
        **base,
        "mean_a": float(joined["a"].mean()),
        "mean_b": float(joined["b"].mean()),
        "mean_diff": float(d.mean()),
        "sd_diff": float(d.std(ddof=1)),
        "ci_low": float(np.percentile(boots, 2.5)),
        "ci_high": float(np.percentile(boots, 97.5)),
        "wilcoxon_p": p,
        "wins": int((d >= TIE).sum()),  # PLAN D8: a tie is |d| < 1e-4
        "ties": int((np.abs(d) < TIE).sum()),
        "losses": int((d <= -TIE).sum()),
    }


def slug(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")


def slugged(pairs: list[tuple[str, dict]]) -> dict:
    """Contrast labels as short keys the LaTeX report can cite (Project Report/build.py)."""
    return {slug(label): {**stats, "label": label} for label, stats in pairs}


def describe(values) -> dict:
    v = pd.Series(values).dropna()
    return {"n": int(len(v)), "mean": float(v.mean()), "sd": float(v.std(ddof=1))}


def fmt_p(p: float) -> str:
    if math.isnan(p):
        return "n/a"
    return "< 0.001" if p < 0.001 else f"{p:.3f}"


def contrast_table(rows: list[tuple[str, dict]], unit: str) -> list[str]:
    out = [
        f"| Contrast (a - b) | {unit}: valid / expected | Mean a | Mean b | Mean diff "
        "| SD diff | 95% CI "
        "| Wilcoxon p | Wins / ties / losses (a) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for label, s in rows:
        out.append(
            f"| {label} | {s['n']} / {s['expected']} | {s['mean_a']:.4f} | {s['mean_b']:.4f} | "
            f"{s['mean_diff']:+.4f} | {s['sd_diff']:.4f} | "
            f"[{s['ci_low']:+.4f}, {s['ci_high']:+.4f}] | "
            f"{fmt_p(s['wilcoxon_p'])} | {s['wins']} / {s['ties']} / {s['losses']} |"
        )
    return out


def counts_line(summary: dict) -> str:
    return (
        f"Run `{summary['run']}` (commit `{summary['commit']}`): cases expected "
        f"{summary['cases_expected']}, attempted {summary['cases_attempted']}, valid "
        f"{summary['cases_ok']}, failed {summary['cases_failed']}; metric jobs "
        f"{summary['jobs_expected']}, valid {summary['jobs_valid']}, failed "
        f"{summary['jobs_failed']}."
    )


def write_report(study: str, title: str, lines: list[str]) -> None:
    folder = ROOT / "Evaluation" / study
    folder.mkdir(parents=True, exist_ok=True)
    header = [f"# {title}", "", "Generated by `Evaluation/analysis/analyze.py`; do not edit.", ""]
    (folder / "REPORT.md").write_text("\n".join(header + lines) + "\n", encoding="utf-8")


def save_figure(fig, study: str, name: str) -> str:
    folder = ROOT / "Evaluation" / study / "figures"
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / name)
    plt.close(fig)
    size = (folder / name).stat().st_size
    if size > 500_000:
        raise RuntimeError(f"{study}/{name} is {size} bytes, over the 500 KB limit")
    return f"figures/{name}"


def gallery(study: str, name: str, rows: list[tuple[str, list[tuple[str, np.ndarray]]]]) -> str:
    """Rows of 1:1 tiles, each row under a thin band naming it (scene, arm or method);
    column meanings are given in REPORT.md and the captions."""
    tiles = []
    width = max(sum(t.shape[1] + 4 for _, t in row) for _, row in rows)
    for title, row in rows:
        band = np.ones((14, width, 3), np.float32)
        cv2.putText(
            band, title, (2, 11), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (0.1, 0.1, 0.1), 1, cv2.LINE_AA
        )
        strip = np.hstack([np.pad(t, ((0, 0), (0, 4), (0, 0)), constant_values=1) for _, t in row])
        strip = np.pad(strip, ((0, 4), (0, width - strip.shape[1]), (0, 0)), constant_values=1)
        tiles += [band, strip.astype(np.float32)]
    folder = ROOT / "Evaluation" / study / "figures"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    write_image(path, np.vstack(tiles).astype(np.float32))
    if path.stat().st_size > 500_000:
        raise RuntimeError(f"{path} exceeds 500 KB")
    return f"figures/{name}"


def crop(image: np.ndarray, c: dict) -> np.ndarray:
    return image[c["y"] : c["y"] + c["size"], c["x"] : c["x"] + c["size"]]


def thumbnail(image: np.ndarray, height: int = 160) -> np.ndarray:
    h, w = image.shape[:2]
    size = (max(1, round(w * height / h)), height)
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA)


def fused(frame: pd.DataFrame, case_id: str) -> np.ndarray:
    return read_image(ROOT / frame.set_index("id").loc[case_id, "fused"])


# --- studies -----------------------------------------------------------------------


def static(numbers: dict) -> None:
    run = latest_run("static")
    if run is None:
        return
    frame, summary = load_run(run)
    table = frame.pivot(index="scene", columns="method", values="score_own")[list(METHODS)]
    (ROOT / "Evaluation" / "static").mkdir(parents=True, exist_ok=True)
    table.to_csv(ROOT / "Evaluation" / "static" / "scores.csv", float_format="%.6f")
    contrasts = [
        ("SPD baseline - Mertens (primary)", paired(table["spd_baseline"], table["mertens"])),
        ("SPD robust - Mertens", paired(table["spd_robust"], table["mertens"])),
        ("SPD robust - SPD baseline", paired(table["spd_robust"], table["spd_baseline"])),
    ]
    manifest = load_manifest("mefb")
    order = manifest.source["mat_method_order"]
    metric = manifest.source["metrics"].index("MEF_SSIM")
    stored = scipy.io.loadmat(
        data_root() / "external/MEFB/output/evaluation_metrics/evaluationMetrics.mat"
    )["resultsMetrics"]
    context = {
        name: float(
            np.mean(
                [stored[s.extras["mefb_index"], order.index(name), metric] for s in manifest.scenes]
            )
        )
        for name in order
    }
    # Context (PLAN P4): MEFB's 21 stored methods plus the Mertens row MEFB lacks. The
    # controlled three-method comparison stays in the tables above, not in this ranking.
    ranking = [("Mertens (ours, added)", float(table["mertens"].mean()), "ours (classical)")]
    ranking += [
        (name, v, "published, learned" if name in LEARNED else "published, classical")
        for name, v in context.items()
    ]
    ranking.sort(key=lambda r: -r[1])
    jpeg_pairs = sum(
        s.extras["fused"]["SPD_MEF"]["path"].lower().endswith(".jpg") for s in manifest.scenes
    )

    fig, ax = plt.subplots(figsize=(6.2, 3.0))
    for i, m in enumerate(METHODS):
        label, colour, marker = STYLE[m]
        values = table[m].to_numpy()
        x = i + np.random.default_rng(i).uniform(-0.18, 0.18, len(values))
        ax.scatter(x, values, s=10, color=colour, marker=marker, alpha=0.7, linewidths=0)
        ax.boxplot(
            values,
            positions=[i],
            widths=0.5,
            showfliers=False,
            medianprops={"color": "#0b0b0b"},
            boxprops={"color": "#52514e"},
            whiskerprops={"color": "#52514e"},
            capprops={"color": "#52514e"},
        )
    ax.set_xticks(range(3), [STYLE[m][0] for m in METHODS])
    ax.set_ylabel("MEF-SSIM (per pair)")
    ax.set_title("MEFB, 100 pairs, native size", loc="left")
    fig_scores = save_figure(fig, "static", "scores.png")

    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    colours = {
        "ours (classical)": "#2a78d6",
        "published, classical": "#8a8984",
        "published, learned": "#c9c8c2",
    }
    ax.barh(
        [r[0] for r in ranking][::-1],
        [r[1] for r in ranking][::-1],
        color=[colours[r[2]] for r in ranking][::-1],
        height=0.7,
    )
    ax.set_xlim(min(r[1] for r in ranking) - 0.02, 1.0)
    ax.set_xlabel("Mean MEF-SSIM over 100 pairs")
    handles = [Patch(color=colour, label=kind) for kind, colour in colours.items()]
    ax.legend(handles=handles, loc="lower right")
    ax.set_title("Context: MEFB's 21 methods (stored) with Mertens added", loc="left")
    fig_context = save_figure(fig, "static", "context.png")

    crops = json.loads((ROOT / "Evaluation/manifests/study_crops.json").read_text())["mefb"]
    stacks = {}

    def stack_of(scene_id):
        if scene_id not in stacks:
            stacks[scene_id] = load_stack(manifest.scene(scene_id))
        return stacks[scene_id]

    def crop_row(scene_id, kind):
        c = crops[scene_id][kind]
        st = stack_of(scene_id)
        row = [("dark", crop(st[0], c)), ("bright", crop(st[-1], c))]
        return row + [(m, crop(fused(frame, f"{scene_id}--{m}"), c)) for m in METHODS]

    def thumb(image, height=160):
        h, w = image.shape[:2]
        return cv2.resize(
            image, (max(1, round(w * height / h)), height), interpolation=cv2.INTER_AREA
        )

    def thumb_row(scene_id):
        st = stack_of(scene_id)
        images = [st[0], st[-1]] + [fused(frame, f"{scene_id}--{m}") for m in METHODS]
        return [(str(i), thumb(im)) for i, im in enumerate(images)]

    # 1. the five largest |baseline - Mertens| disagreements, edge crops at 1:1
    gap = (table["spd_baseline"] - table["mertens"]).abs().sort_values(ascending=False)
    disagreements = list(gap.index[:5])
    fig_disagree = gallery(
        "static", "disagreements.jpg", [(s, crop_row(s, "edges")) for s in disagreements]
    )
    # 2. the five lowest-scoring pairs per method, whole images
    lowest = {m: list(table[m].sort_values().index[:5]) for m in METHODS}
    fig_lowest = {
        m: gallery("static", f"lowest_{m}.jpg", [(s, thumb_row(s)) for s in ids])
        for m, ids in lowest.items()
    }
    # 3. one gallery per crop kind, six pairs drawn with seed 0 among informative crops
    kind_figs, kind_ids = {}, {}
    for kind in ("highlights", "shadows", "texture", "edges"):
        pool = sorted(s for s in table.index if crops[s][kind]["informative"])
        ids = [pool[i] for i in sorted(np.random.default_rng(0).choice(len(pool), 6, False))]
        kind_ids[kind] = ids
        kind_figs[kind] = gallery(
            "static", f"crops_{kind}.jpg", [(s, crop_row(s, kind)) for s in ids]
        )
    # 4. contact sheets for every pair (dashboard only; dataset pixels stay out of git)
    sheets = RESULTS / "visual" / "static"
    sheets.mkdir(parents=True, exist_ok=True)
    for scene_id in table.index:
        row = thumb_row(scene_id)
        strip = np.hstack([np.pad(t, ((0, 0), (0, 4), (0, 0)), constant_values=1) for _, t in row])
        write_image(sheets / f"{scene_id}.jpg", strip.astype(np.float32))
    stacks.clear()

    diag_cols = ["laplacian_variance", "local_contrast", "near_black_pct", "near_white_pct"]
    diag = frame.groupby("method")[[f"diagnostics.{d}" for d in diag_cols]].mean()
    lines = [
        "## In plain words",
        "",
        f"On all 100 MEFB pairs, scored with the official MEF-SSIM, baseline SPD-MEF averages "
        f"{table['spd_baseline'].mean():.4f}, Mertens {table['mertens'].mean():.4f} and robust "
        f"SPD-MEF {table['spd_robust'].mean():.4f}. Robust SPD-MEF is built for motion; on "
        "these static pairs its consistency check discards information, which lowers its score "
        "(it is reported alongside, not as the primary static method, PROTOCOL.md D5).",
        "",
        counts_line(summary),
        "",
        "## Per-method summary (MEF-SSIM, 100 pairs)",
        "",
        "| Method | Mean | SD | Min | Max |",
        "|---|---|---|---|---|",
    ]
    for m in METHODS:
        v = table[m]
        lines.append(
            f"| {STYLE[m][0]} | {v.mean():.4f} | {v.std(ddof=1):.4f} | {v.min():.4f} | "
            f"{v.max():.4f} |"
        )
    lines += [
        "",
        "## Paired contrasts",
        "",
        *contrast_table(contrasts, "pairs"),
        "",
        f"![per-pair scores]({fig_scores})",
        "",
        "## Context: MEFB's published methods, with Mertens added",
        "",
        "Context only, not part of the controlled comparison above. MEFB's stored MEF-SSIM "
        "values (reproduced in M0 to 5e-6) are for its archived outputs, at native size and "
        f"with the same metric code; {jpeg_pairs} of the 100 pairs' archived outputs are JPEG, "
        "and each method's generation settings are MEFB's, not ours. Mertens is not one of "
        "MEFB's 21 methods; this adds it. Learned methods are external context only "
        "(the study protocol).",
        "",
        "| Rank | Method | Mean MEF-SSIM | Kind |",
        "|---|---|---|---|",
    ]
    lines += [f"| {i} | {n} | {v:.4f} | {k} |" for i, (n, v, k) in enumerate(ranking, 1)]
    lines += [
        "",
        f"![context]({fig_context})",
        "",
        "## Diagnostics (means; descriptive only)",
        "",
        "| Method | Laplacian variance | Local contrast | Near-black % | Near-white % |",
        "|---|---|---|---|---|",
    ]
    for m in METHODS:
        r = diag.loc[m]
        lines.append(
            f"| {STYLE[m][0]} | {r.iloc[0]:.5f} | {r.iloc[1]:.4f} | {r.iloc[2]:.2f} | "
            f"{r.iloc[3]:.2f} |"
        )
    columns = "Columns: darkest input, brightest input, Mertens, SPD-MEF baseline, SPD-MEF robust."
    lines += [
        "",
        "## Visual evidence",
        "",
        "Selection rules fixed in PROTOCOL.md P4; crops are input-only and 1:1. " + columns,
        "",
        "**Largest disagreements** between baseline SPD-MEF and Mertens (edge/halo crops): "
        f"{', '.join(disagreements)}.",
        "",
        f"![disagreements]({fig_disagree})",
        "",
    ]
    for m in METHODS:
        lines += [
            f"**Five lowest-scoring pairs for {STYLE[m][0]}** (whole images): "
            f"{', '.join(lowest[m])}.",
            "",
            f"![lowest {m}]({fig_lowest[m]})",
            "",
        ]
    for kind in ("highlights", "shadows", "texture", "edges"):
        lines += [
            f"**{kind.title()} crops**, six pairs drawn with seed 0 among informative crops: "
            f"{', '.join(kind_ids[kind])}.",
            "",
            f"![{kind}]({kind_figs[kind]})",
            "",
        ]
    lines.append("Contact sheets of all 100 pairs: `results/visual/static/` (dashboard).")
    # Why robust SPD-MEF loses on static pairs: share of the non-reference exposure's
    # patches that pass its consistency test, on the three pairs where it trails the
    # baseline most (the authors' rule picks the reference; robust variant, defaults).
    acceptance = {}
    for scene_id in (table["spd_robust"] - table["spd_baseline"]).sort_values().index[:3]:
        st = load_stack(manifest.scene(scene_id))
        _, info = spd_mef.fuse(st, variant="robust", return_intermediates=True)
        mask, ref = np.asarray(info["consistency"]), int(info["reference_index"])
        others = [k for k in range(len(st)) if k != ref]
        acceptance[scene_id] = float(np.mean([mask[k].mean() for k in others]) * 100)
    lines += [
        "",
        "Robust SPD-MEF patch acceptance (share of the non-reference exposure's patches "
        "passing its consistency test) on the three pairs where it trails the baseline most: "
        + ", ".join(f"{k} {v:.1f}%" for k, v in acceptance.items())
        + ".",
    ]
    write_report("static", "CO3: static comparison on MEFB", lines)
    numbers["static"] = {
        "summary": summary,
        "means": {m: describe(table[m]) for m in METHODS},
        "contrasts": slugged(contrasts),
        "context_count": len(context),
        "context_rank_mertens": [r[0] for r in ranking].index("Mertens (ours, added)") + 1,
        "jpeg_pairs": int(jpeg_pairs),
        "robust_acceptance": acceptance,
    }


def config_seeds(run: Path) -> list:
    return json.loads((run / "provenance.json").read_text())["config"]["perturbation"]["seeds"]


def misalignment(numbers: dict) -> None:
    run = latest_run("misalignment")
    if run is None:
        return
    frame, summary = load_run(run)
    c = "condition."
    frame["seed_key"] = frame[f"{c}seed"].fillna(0)
    # seed means first, then scenes (PROTOCOL.md D8)
    keys = ["scene", "method", f"{c}arm", f"{c}kind", f"{c}magnitude"]
    seeds = len(config_seeds(run))
    per_scene = frame.groupby(keys)["score_clean"].agg(["mean", "count", "size"]).reset_index()
    # a scene mean needs every expected seed (1 for the seedless zero arms), else it is missing
    owed = np.where(
        per_scene[f"{c}arm"].isin(["raw", "control"]) & (per_scene[f"{c}kind"] == "none"), 1, seeds
    )
    per_scene["score_clean"] = per_scene["mean"].where(per_scene["count"] == owed)
    incomplete_units = int((per_scene["count"] != owed).sum())
    zero = per_scene[per_scene[f"{c}kind"] == "none"]
    curves = {}
    for kind in ("translation", "rotation"):
        part = pd.concat(
            [per_scene[per_scene[f"{c}kind"] == kind], zero.assign(**{f"{c}kind": kind})]
        )
        curves[kind] = (
            part.groupby(["method", f"{c}arm", f"{c}magnitude"])["score_clean"]
            .agg(["mean", lambda s: s.std(ddof=1), "count"])
            .reset_index()
        )
        curves[kind].columns = ["method", "arm", "magnitude", "mean", "sd", "n"]
    arms = ("raw", "ecc", "sift", "control")
    fig, axes = plt.subplots(2, 4, figsize=(9.5, 5.2), sharey=True, layout="constrained")
    for row, kind in enumerate(("translation", "rotation")):
        for col, arm in enumerate(arms):
            ax = axes[row, col]
            for m in METHODS:
                label, colour, marker = STYLE[m]
                d = curves[kind][(curves[kind]["method"] == m) & (curves[kind]["arm"] == arm)]
                ax.errorbar(
                    d["magnitude"],
                    d["mean"],
                    yerr=d["sd"],
                    color=colour,
                    marker=marker,
                    markersize=4,
                    capsize=2,
                    linewidth=1.5,
                    label=label,
                )
            ax.set_title(f"{arm} - {kind}", loc="left", fontsize=8)
            ax.set_xlabel("pixels" if kind == "translation" else "degrees")
            if col == 0:
                ax.set_ylabel("MEF-SSIM vs clean pair")
    axes[0, 0].legend(fontsize=7, loc="lower left")
    fig_curves = save_figure(fig, "misalignment", "curves.png")

    reg = frame[frame["registration.endpoint_error_px"].notna() & (frame["method"] == "mertens")]
    reg_table = (
        reg.groupby([f"{c}arm", f"{c}kind", f"{c}magnitude"])["registration.endpoint_error_px"]
        .agg(["mean", "max", "count"])
        .reset_index()
    )

    def count_false(s):
        return int((~s.astype(bool)).sum())

    failures = reg.groupby(f"{c}arm")["registration.converged"].apply(count_false)
    support = reg.groupby(f"{c}arm")["registration.support_ok"].apply(count_false)

    def at(kind, arm, magnitude, method):
        d = curves[kind]
        return d[(d.method == method) & (d.arm == arm) & (d.magnitude == magnitude)]["mean"].iloc[0]

    lines = [
        "## In plain words",
        "",
        "Fifteen aligned MEFB pairs; the darker exposure is shifted or rotated by known "
        "amounts and each method's fused image is scored against the clean pair. "
        "Raw (unregistered) results and registered results are kept apart (PROTOCOL.md 7).",
        "",
        counts_line(summary),
        "",
        f"![curves]({fig_curves})",
        "",
        "Mean ± SD over scenes, after averaging the three seeds within each scene. A scene "
        "mean needs every expected seed; scene/condition units with a missing seed: "
        f"{incomplete_units}.",
        "",
        "Protocol note: a one-scene, unscored implementation audit (dirty tree, recorded in "
        "`results/misalignment/*-audit1`) ran before the study's definition commit. It "
        "checked the zero-magnitude controls and registration error; no definition changed "
        "after it, and the reported run is a clean run of the committed definition.",
        "",
        "## MEF-SSIM at zero and at the largest perturbation (mean over scenes)",
        "",
        "| Method | Arm | Zero | 4 px | 1 deg |",
        "|---|---|---|---|---|",
    ]
    rows_numbers = {}
    for m in METHODS:
        for arm in arms:
            z = at("translation", arm, 0.0, m)
            t4 = at("translation", arm, 4.0, m)
            r1 = at("rotation", arm, 1.0, m)
            rows_numbers[f"{m}/{arm}"] = {"zero": z, "t4": t4, "r1": r1}
            lines.append(f"| {STYLE[m][0]} | {arm} | {z:.4f} | {t4:.4f} | {r1:.4f} |")
    drop = {}
    stats = []
    for m in METHODS:
        s4 = per_scene[(per_scene["method"] == m) & (per_scene[f"{c}arm"] == "raw")]
        big = s4[(s4[f"{c}kind"] == "translation") & (s4[f"{c}magnitude"] == 4.0)]
        a = big.set_index("scene")["score_clean"]
        b = s4[s4[f"{c}kind"] == "none"].set_index("scene")["score_clean"]
        drop[m] = paired(a, b)
        stats.append((f"{STYLE[m][0]}: raw 4 px - zero", drop[m]))
    for arm in ("ecc", "sift"):
        for m in METHODS:
            sub = per_scene[
                (per_scene["method"] == m)
                & (per_scene[f"{c}kind"] == "translation")
                & (per_scene[f"{c}magnitude"] == 4.0)
            ]
            a = sub[sub[f"{c}arm"] == arm].set_index("scene")["score_clean"]
            b = sub[sub[f"{c}arm"] == "raw"].set_index("scene")["score_clean"]
            stats.append((f"{STYLE[m][0]}: {arm} - raw at 4 px", paired(a, b)))
    for arm in ("ecc", "sift"):  # residual loss: registered 4 px vs the clean pair (raw zero)
        for m in METHODS:
            sub = per_scene[per_scene["method"] == m]
            a = sub[
                (sub[f"{c}arm"] == arm)
                & (sub[f"{c}kind"] == "translation")
                & (sub[f"{c}magnitude"] == 4.0)
            ].set_index("scene")["score_clean"]
            b = sub[(sub[f"{c}arm"] == "raw") & (sub[f"{c}kind"] == "none")].set_index("scene")[
                "score_clean"
            ]
            stats.append((f"{STYLE[m][0]}: {arm} 4 px - clean", paired(a, b)))
    for arm in ("raw",):
        sub = per_scene[
            (per_scene[f"{c}arm"] == arm)
            & (per_scene[f"{c}kind"] == "translation")
            & (per_scene[f"{c}magnitude"] == 4.0)
        ]
        piv = sub.pivot(index="scene", columns="method", values="score_clean")
        for m in ("spd_baseline", "spd_robust"):
            stats.append((f"{STYLE[m][0]} - Mertens, raw 4 px", paired(piv[m], piv["mertens"])))
    lines += [
        "",
        "## Paired contrasts (15 scenes)",
        "",
        *contrast_table(stats, "scenes"),
        "",
        "## Registration error against ground truth (px, 5x5 interior grid)",
        "",
        "| Arm | Kind | Magnitude | Mean | Max | n |",
        "|---|---|---|---|---|---|",
    ]
    for _, r in reg_table.iterrows():
        lines.append(
            f"| {r[f'{c}arm']} | {r[f'{c}kind']} | {r[f'{c}magnitude']:g} | "
            f"{r['mean']:.3f} | {r['max']:.3f} | {r['count']} |"
        )
    lines += [
        "",
        f"Registration failures (identity kept, case still scored): "
        f"{dict(failures)}. Support violations (correction reaches the scored area): "
        f"{dict(support)}.",
    ]
    # visual: double edges at the largest translation
    # the scene where raw Mertens loses most at 4 px: the clearest double edges
    raw4 = per_scene[(per_scene["method"] == "mertens") & (per_scene[f"{c}arm"] == "raw")]
    zero_m = raw4[raw4[f"{c}kind"] == "none"].set_index("scene")["score_clean"]
    t4 = raw4[(raw4[f"{c}kind"] == "translation") & (raw4[f"{c}magnitude"] == 4.0)]
    scene_id = (zero_m - t4.set_index("scene")["score_clean"]).idxmax()
    crops = json.loads((ROOT / "Evaluation/manifests/study_crops.json").read_text())["mefb"][scene_id]
    edge = {
        **crops["edges"],
        "y": max(crops["edges"]["y"] - 24, 0),
        "x": max(crops["edges"]["x"] - 24, 0),
    }
    rows = []
    for arm in ("raw", "ecc", "control"):
        cond = f"{arm}-translation-4-s1701"
        rows.append(
            (arm, [(m, crop(fused(frame, f"{scene_id}--{cond}--{m}"), edge)) for m in METHODS])
        )
    rows.insert(
        0,
        (
            "clean",
            [(m, crop(fused(frame, f"{scene_id}--raw-none-0-sx--{m}"), edge)) for m in METHODS],
        ),
    )
    fig_gallery = gallery("misalignment", "double_edges.jpg", rows)
    sheets = RESULTS / "visual" / "misalignment"  # every scene: clean / raw / ECC / control
    sheets.mkdir(parents=True, exist_ok=True)
    for sid in sorted(frame["scene"].unique()):
        grid = []
        for cond in (  # rows: clean, raw, ECC, control (4 px, seed 1701)
            "raw-none-0-sx",
            "raw-translation-4-s1701",
            "ecc-translation-4-s1701",
            "control-translation-4-s1701",
        ):
            grid.append(
                np.hstack([thumbnail(fused(frame, f"{sid}--{cond}--{m}")) for m in METHODS])
            )
        write_image(sheets / f"{sid}.jpg", np.vstack(grid).astype(np.float32))
    lines += [
        "",
        "## Visual check: double edges",
        "",
        f"{scene_id} (the scene where raw Mertens loses most at 4 px), edge crop at 1:1. "
        "Rows: clean, raw 4 px, ECC-registered 4 px, "
        "common-motion control 4 px (seed 1701). Columns: Mertens, SPD-MEF baseline, "
        "SPD-MEF robust.",
        "",
        f"![double edges]({fig_gallery})",
    ]
    write_report("misalignment", "CO5: controlled misalignment", lines)
    numbers["misalignment"] = {
        "summary": summary,
        "table": rows_numbers,
        "contrasts": slugged(stats),
        "registration_failures": {k: int(v) for k, v in failures.items()},
        "incomplete_units": incomplete_units,
        "reg_error_max": {
            a: float(reg[reg[f"{c}arm"] == a]["registration.endpoint_error_px"].max())
            for a in ("ecc", "sift")
        },
        "reg_error_mean": {
            a: float(reg[reg[f"{c}arm"] == a]["registration.endpoint_error_px"].mean())
            for a in ("ecc", "sift")
        },
    }


def published_srcc() -> dict:
    """Fang et al. 2020 Table II, MEF-SSIMd column, as transcribed in Evaluation/m4."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "validate_mef_ssimd", ROOT / "Evaluation/m4/validate_mef_ssimd.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return {k: v[1] for k, v in module.PUBLISHED.items()}


def dynamic(numbers: dict) -> None:
    run = latest_run("dynamic")
    if run is None:
        return
    frame, summary = load_run(run)
    frame["name"] = frame["method"].str.replace("published:", "", regex=False)
    ours = frame[~frame["method"].str.startswith("published:")]
    theirs = frame[frame["method"].str.startswith("published:")]
    srcc = {}
    for scene, part in theirs.groupby("scene"):
        part = part.dropna(subset=["score_own"])
        srcc[scene] = float(spearmanr(part["score_own"], part["mos"]).statistic)
    complete = [s for s, part in theirs.groupby("scene") if part["score_own"].notna().sum() == 9]
    table = ours.pivot(index="scene", columns="method", values="score_own")[list(METHODS)]
    ranks = {}
    for m in METHODS:
        r = []
        for scene in table.index:
            pool = theirs[theirs.scene == scene]["score_own"].dropna().tolist()
            r.append(1 + sum(v > table.loc[scene, m] for v in pool))
        ranks[m] = r
    contrasts = [
        ("SPD robust - Mertens", paired(table["spd_robust"], table["mertens"])),
        ("SPD baseline - Mertens", paired(table["spd_baseline"], table["mertens"])),
        ("SPD robust - SPD baseline", paired(table["spd_robust"], table["spd_baseline"])),
    ]
    db_mean = theirs.groupby("name")["score_own"].mean().sort_values(ascending=False)

    fig, ax = plt.subplots(figsize=(7.0, 3.2))
    scenes = list(table.index)
    for i, scene in enumerate(scenes):
        pool = theirs[theirs.scene == scene]["score_own"].dropna()
        ax.scatter([i] * len(pool), pool, s=12, color="#c9c8c2", marker="_", linewidths=1.5)
    for m in METHODS:
        label, colour, marker = STYLE[m]
        ax.scatter(
            range(len(scenes)), table[m], s=22, color=colour, marker=marker, label=label, zorder=3
        )
    ax.scatter([], [], color="#c9c8c2", marker="_", label="database's 9 methods")
    ax.set_xticks(range(len(scenes)), scenes, rotation=60, ha="right", fontsize=7)
    ax.set_ylabel("MEF-SSIMd")
    ax.legend(fontsize=7, ncol=4, loc="lower left")
    ax.set_title("DeghostingIQA, 20 dynamic sequences", loc="left")
    fig_scores = save_figure(fig, "dynamic", "scores.png")

    crops = json.loads((ROOT / "Evaluation/manifests/study_crops.json").read_text())["deghostingiqa"]
    # Mertens minus robust, ascending: the first four are where Mertens trails most.
    worst = (table["mertens"] - table["spd_robust"]).sort_values().index[:4]
    rows = []
    for scene in worst:
        c = crops[scene]["motion"]
        row = [(m, crop(fused(frame, f"{scene}--{m}"), c)) for m in METHODS]
        # the highest MEF-SSIMd among the scene's readable database outputs
        best = theirs[theirs.scene == scene].sort_values("score_own", ascending=False).iloc[0]
        row.append(("best db", crop(read_image(ROOT / best["fused"]), c)))
        rows.append((f"{scene}; db: {str(best['method']).removeprefix('published:')}", row))
    fig_gallery = gallery("dynamic", "ghosting.jpg", rows)
    robust_worst = list(table["spd_robust"].sort_values().index[:4])
    rows = []
    for scene in robust_worst:
        c = crops[scene]["motion"]
        rows.append((scene, [(m, crop(fused(frame, f"{scene}--{m}"), c)) for m in METHODS]))
    fig_robust_worst = gallery("dynamic", "robust_worst.jpg", rows)
    sheets = RESULTS / "visual" / "dynamic"
    sheets.mkdir(parents=True, exist_ok=True)
    for scene in table.index:
        strip = [thumbnail(fused(frame, f"{scene}--{m}")) for m in METHODS]
        write_image(sheets / f"{scene}.jpg", np.hstack(strip).astype(np.float32))
    m4 = float(np.mean(list(srcc.values())))
    m4_complete = float(np.mean([srcc[s] for s in complete]))
    published = published_srcc()
    differing = {k: (srcc[k], v) for k, v in published.items() if abs(srcc[k] - v) > 0.001}
    lines = [
        "## In plain words",
        "",
        "All 20 dynamic sequences, at the database's own image size, scored with the "
        "official MEF-SSIMd. The database's own 9 outputs per scene were scored through the "
        "same path, so our methods can be placed among them. MOS exists only for the "
        "database's images; for ours, 'checked against MOS' means the metric's agreement "
        "with MOS (below) plus this ranking. No scene met the prespecified camera-motion "
        "flag rule (`scripts/audit_camera_motion.py`: ECC and SIFT agree within 1 px and "
        "both exceed 1.5 px), a check of limited sensitivity; so there is no registered arm.",
        "",
        counts_line(summary),
        "",
        "## Metric check (reproduces M4)",
        "",
        f"Per scene, our SRCC matches Fang et al.'s Table II within 0.001 on "
        f"{len(published) - len(differing)} of {len(published)} scenes. Differing: "
        + "; ".join(f"{k} {a:.3f} vs {b:.3f}" for k, (a, b) in sorted(differing.items()))
        + ". Wroclav has 8 readable outputs (one file is corrupt upstream); the Brunswick "
        "difference is unexplained (Evaluation/m4/MEF_SSIMD_CHECK.md).",
        "",
        f"Per-scene SRCC between MEF-SSIMd and MOS over the database's readable outputs: "
        f"mean {m4:.4f} over 20 scenes; {m4_complete:.4f} over the {len(complete)} scenes "
        "with all 9 outputs readable. Published (Fang et al. 2020, Table II): 0.730 printed, "
        "0.7316 from its column.",
        "",
        "## Our methods (MEF-SSIMd)",
        "",
        "| Method | Mean | SD | Median rank among the database's methods (1 = best) |",
        "|---|---|---|---|",
    ]
    for m in METHODS:
        lines.append(
            f"| {STYLE[m][0]} | {table[m].mean():.4f} | {table[m].std(ddof=1):.4f} | "
            f"{np.median(ranks[m]):.1f} |"
        )
    lines += [
        "",
        *contrast_table(contrasts, "scenes"),
        "",
        f"![scores]({fig_scores})",
        "",
        "## Database methods (mean MEF-SSIMd over readable outputs)",
        "",
        "| Method | Mean |",
        "|---|---|",
    ]
    lines += [f"| {n} | {v:.4f} |" for n, v in db_mean.items()]
    lines += [
        "",
        "## Visual check: moving-object crops",
        "",
        f"Scenes where Mertens trails robust SPD-MEF most ({', '.join(worst)}); "
        "moving-boundary crops at 1:1. Columns: Mertens, SPD-MEF baseline, SPD-MEF "
        "robust, the database's best-scoring output.",
        "",
        f"![ghosting]({fig_gallery})",
        "",
        f"Robust SPD-MEF's own four lowest-scoring scenes ({', '.join(robust_worst)}), same "
        "crops; columns: Mertens, SPD-MEF baseline, SPD-MEF robust.",
        "",
        f"![robust worst]({fig_robust_worst})",
    ]
    write_report("dynamic", "CO6: dynamic scenes (DeghostingIQA)", lines)
    numbers["dynamic"] = {
        "summary": summary,
        "means": {m: describe(table[m]) for m in METHODS},
        "contrasts": slugged(contrasts),
        "srcc_mean": m4,
        "srcc_complete": m4_complete,
        "complete_scenes": len(complete),
        "median_rank": {m: float(np.median(ranks[m])) for m in METHODS},
    }


def exposure(numbers: dict) -> None:
    run = latest_run("exposure")
    if run is None:
        return
    frame, summary = load_run(run)
    frame["selection"] = frame["condition.selection"]
    five = frame["selection"] == "five"  # own inputs = the common five-set: one job, two names
    frame.loc[five, "score_own"] = frame.loc[five, "score_common"]
    order = ["two", "three", "five", "close", "dark", "bright"]
    agg = {}
    for measure in ("score_common", "score_own", "reference_psnr", "reference_ssim"):
        agg[measure] = frame.pivot_table(
            index="selection", columns="method", values=measure, aggfunc="mean"
        ).reindex(order)[list(METHODS)]
    fig, axes = plt.subplots(1, 2, figsize=(8.5, 3.0))
    for ax, measure, title in (
        (axes[0], "score_common", "MEF-SSIM vs common five-set"),
        (axes[1], "reference_psnr", "PSNR vs SICE reference (dB)"),
    ):
        for m in METHODS:
            label, colour, marker = STYLE[m]
            # counts form a sequence (line); selections are separate categories (markers)
            ax.plot(order[:3], agg[measure][m][:3], color=colour, marker=marker, label=label)
            ax.plot(order[3:], agg[measure][m][3:], color=colour, marker=marker, linestyle="none")
        ax.set_title(title, loc="left")
        ax.axvline(2.5, color="#c9c8c2", linewidth=1)
    axes[0].legend(fontsize=7)
    fig_main = save_figure(fig, "exposure", "selections.png")
    stats = []
    for m in METHODS:
        piv = frame[frame.method == m].pivot(
            index="scene", columns="selection", values="score_common"
        )
        stats.append((f"{STYLE[m][0]}: five - three", paired(piv["five"], piv["three"])))
        stats.append((f"{STYLE[m][0]}: three - two", paired(piv["three"], piv["two"])))
        stats.append((f"{STYLE[m][0]}: wide three - close", paired(piv["three"], piv["close"])))
    manifest = load_manifest("sice_study")
    sheets = RESULTS / "visual" / "exposure"
    sheets.mkdir(parents=True, exist_ok=True)
    for scene in sorted(frame["scene"].unique()):
        grid = [
            np.hstack([thumbnail(fused(frame, f"{scene}--{sel}--{m}"), 120) for sel in order])
            for m in METHODS
        ]
        write_image(sheets / f"{scene}.jpg", np.vstack(grid).astype(np.float32))
    worst_rows = []
    for m in METHODS:
        sub = frame[(frame.method == m) & (frame.selection == "five")]
        for scene in sub.sort_values("score_common")["scene"][:2]:
            ref = read_image(data_root() / manifest.scene(scene).extras["reference"]["path"])
            worst_rows.append(
                (
                    f"{m} {scene}",
                    [("ref", thumbnail(ref)), (m, thumbnail(fused(frame, f"{scene}--five--{m}")))],
                )
            )
    fig_worst = gallery("exposure", "lowest_five.jpg", worst_rows)
    flags = frame[frame["reference_psnr"] >= 35][["scene", "selection", "method", "reference_psnr"]]
    lines = [
        "## In plain words",
        "",
        "Thirty SICE scenes, each fused from 2, 3 or 5 exposures and from different "
        "three-exposure selections. The main score compares every result with the same "
        "five input exposures, so more or fewer inputs are judged against the same "
        "information. SICE's reference images were picked from 13 methods' outputs, "
        "including Mertens and SPD-MEF, so PSNR/SSIM against them measure agreement with "
        "that pick, not ground truth.",
        "",
        counts_line(summary),
        "",
        f"![selections]({fig_main})",
        "",
    ]
    for measure, title in (
        ("score_common", "MEF-SSIM vs the common five-set (primary; mean ± SD over 30 scenes)"),
        ("score_own", "MEF-SSIM vs each run's own inputs (not comparable across counts)"),
        ("reference_psnr", "PSNR vs SICE reference (dB)"),
        ("reference_ssim", "Luma SSIM vs SICE reference"),
    ):
        lines += [
            f"## {title}",
            "",
            "| Selection | " + " | ".join(STYLE[m][0] for m in METHODS) + " |",
            "|---|---|---|---|",
        ]
        sd = frame.pivot_table(
            index="selection", columns="method", values=measure, aggfunc=lambda v: v.std(ddof=1)
        ).reindex(order)
        for sel in order:
            vals = agg[measure].loc[sel]
            lines.append(
                f"| {sel} | "
                + " | ".join(
                    "—" if pd.isna(vals[m]) else f"{vals[m]:.4f} ± {sd.loc[sel, m]:.4f}"
                    for m in METHODS
                )
                + " |"
            )
        lines.append("")
    lines += [
        "## Paired contrasts (30 scenes, common five-set target)",
        "",
        *contrast_table(stats, "scenes"),
        "",
        "Each method's two lowest-scoring five-exposure outputs (left: the SICE reference; "
        "right: the output), in method order Mertens, SPD-MEF baseline, SPD-MEF robust:",
        "",
        f"![lowest five-exposure outputs]({fig_worst})",
        "",
        f"Outputs reaching >= 35 dB against the reference (flagged, not removed): {len(flags)}.",
    ]
    write_report("exposure", "CO4: exposure count and selection (SICE)", lines)
    numbers["exposure"] = {
        "summary": summary,
        "common": agg["score_common"].round(6).to_dict(),
        "psnr": agg["reference_psnr"].round(4).to_dict(),
        "contrasts": slugged(stats),
        "near_reference_flags": int(len(flags)),
    }


def ablation(numbers: dict) -> None:
    run = latest_run("ablation")
    if run is None:
        return
    frame, summary = load_run(run)
    frame["dataset"] = frame["condition.dataset"]
    frame["setting"] = frame["condition.setting"]
    default = frame[frame.setting == "cues-cse"].set_index("scene")["score_own"]
    frame["delta"] = frame["score_own"] - frame["scene"].map(default)
    ablation_stats = {}
    table = frame.groupby(["dataset", "setting"])["delta"].agg(["mean", "std", "count"])
    lines = [
        "## In plain words",
        "",
        "Mertens with each quality cue switched on or off, with different cue exponents, "
        "and with fewer pyramid levels, on 20 MEFB pairs and 10 SICE scenes. Each setting "
        "is compared with the default (all three cues, exponents 1, full depth) on the "
        "same scene.",
        "",
        counts_line(summary),
        "",
    ]
    fig, axes = plt.subplots(1, 2, figsize=(8.5, 3.0))
    for ax, dataset in zip(axes, ("mefb", "sice"), strict=True):
        depth = frame[(frame.dataset == dataset) & frame.setting.str.startswith("depth-")].copy()
        depth["levels"] = depth.setting.str[6:].astype(int)
        g = depth.groupby("levels")["delta"].agg(["mean", "std"])
        ax.errorbar(g.index, g["mean"], yerr=g["std"], color="#2a78d6", marker="o", capsize=2)
        ax.axhline(0, color="#52514e", linewidth=1)
        ax.set_title(f"{dataset.upper()}: MEF-SSIM change vs default depth", loc="left")
        ax.set_xlabel("total pyramid levels (1 = per-pixel blending)")
    fig_depth = save_figure(fig, "ablation", "depth.png")
    for dataset in ("mefb", "sice"):
        lines += [
            f"## {dataset.upper()}: each setting minus the default (paired over scenes)",
            "",
        ]
        sub = frame[frame.dataset == dataset]
        piv = sub.pivot(index="scene", columns="setting", values="score_own")
        rows = [(s, paired(piv[s], piv["cues-cse"])) for s in piv.columns if s != "cues-cse"]
        rows.sort(key=lambda r: r[1]["mean_diff"])
        lines += [*contrast_table(rows, "scenes"), ""]
        ablation_stats[dataset] = slugged(rows)
    highlight_stats, shallower = {}, {}
    for dataset in ("mefb", "sice"):
        sub = frame[frame.dataset == dataset]
        hl = sub.pivot(index="scene", columns="setting", values="highlight_mean_rgb_098_pct")
        st = paired(hl["cues-cse"], hl["depth-2"])
        diff = hl["cues-cse"] - hl["depth-2"]
        st.update(
            increases=int((diff > 0).sum()),
            unchanged=int((diff == 0).sum()),
            decreases=int((diff < 0).sum()),
        )
        highlight_stats[dataset] = st
        scores = sub.pivot(index="scene", columns="setting", values="score_own")
        depth_cols = [col for col in scores.columns if col.startswith("depth-")]
        best = scores[depth_cols].max(axis=1)
        shallower[dataset] = {
            "scenes": int((best > scores["cues-cse"]).sum()),
            "of": int(len(scores)),
        }
        lines += [
            f"**{dataset.upper()} highlight diagnostic, default minus depth 2** (near-white "
            f"share in the highlight crop, percentage points): mean {st['mean_diff']:+.2f}, "
            f"CI [{st['ci_low']:+.2f}, {st['ci_high']:+.2f}], Wilcoxon p "
            f"{fmt_p(st['wilcoxon_p'])} (descriptive); {st['increases']} scenes increase, "
            f"{st['unchanged']} unchanged, {st['decreases']} decrease. A shallower depth "
            f"scores higher than the default on {shallower[dataset]['scenes']} of "
            f"{shallower[dataset]['of']} scenes. Deeper settings exist only for larger "
            "images, so the depth series is not one matched cohort (scene counts are in the "
            "tables above).",
            "",
        ]
    crops_sice = json.loads((ROOT / "Evaluation/manifests/study_crops.json").read_text())
    rows = []
    for dataset in ("mefb", "sice"):
        sub = frame[frame.dataset == dataset]
        hl = sub.pivot(index="scene", columns="setting", values="highlight_mean_rgb_098_pct")
        for scene in (hl["cues-cse"] - hl["depth-2"]).sort_values().index[-2:]:
            c = crops_sice[dataset][scene]["highlights"]
            tiles = [
                (s_, crop(fused(frame, f"{scene}--{s_}"), c))
                for s_ in ("depth-2", "depth-4", "depth-6", "cues-cse")
            ]
            rows.append((scene, tiles))
    fig_hl = gallery("ablation", "highlights_by_depth.jpg", rows)
    # contact sheets for every scene (dashboard only): depth 1, 2, 4, 6, each single cue,
    # and the default (all cues, full depth)
    sheets = RESULTS / "visual" / "ablation"
    sheets.mkdir(parents=True, exist_ok=True)
    sheet_settings = ("depth-1", "depth-2", "depth-4", "depth-6", "cues-c", "cues-s", "cues-e")
    for scene in sorted(frame.scene.unique()):
        strip = [
            thumbnail(fused(frame, f"{scene}--{s_}"), 120) for s_ in (*sheet_settings, "cues-cse")
        ]
        write_image(sheets / f"{scene}.jpg", np.hstack(strip).astype(np.float32))
    lines += [
        "Highlight crops (1:1) of the two scenes per dataset whose near-white share grows "
        "most from depth 2 to the default; columns: depth 2, 4, 6, default.",
        "",
        f"![highlights by depth]({fig_hl})",
        "",
        "Contact sheets of all 30 scenes: `results/visual/ablation/` (dashboard; columns: "
        "depth 1, 2, 4, 6, contrast only, saturation only, exposedness only, default).",
        "",
    ]
    depth_hl = (
        frame[frame.setting.str.startswith("depth-")]
        .assign(levels=lambda d: d.setting.str[6:].astype(int))
        .groupby(["dataset", "levels"])["highlight_mean_rgb_098_pct"]
        .mean()
    )
    defaults = frame[frame.setting == "cues-cse"]
    default_hl = defaults.groupby("dataset")["highlight_mean_rgb_098_pct"].mean()
    lines += [
        f"![depth]({fig_depth})",
        "",
        "## The earlier depth observation, tested across scenes",
        "",
        "Share of highlight-crop pixels with mean RGB >= 0.98 (Evaluation/m2/DEPTH.md measure), "
        "mean over scenes:",
        "",
        "| Dataset | Levels | Near-white % |",
        "|---|---|---|",
    ]
    for (dataset, levels), v in depth_hl.items():
        lines.append(f"| {dataset} | {levels} | {v:.2f} |")
    for dataset, v in default_hl.items():
        lines.append(f"| {dataset} | default (full) | {v:.2f} |")
    write_report("ablation", "CO7: Mertens ablations", lines)
    numbers_extra = {"contrasts": ablation_stats}
    numbers["ablation"] = {
        "summary": summary,
        "deltas": {f"{d}/{k}": float(r["mean"]) for (d, k), r in table.iterrows()},
        "highlight_default": default_hl.to_dict(),
        "highlight_by_depth": {f"{d}_{lv}": float(v) for (d, lv), v in depth_hl.items()},
        "highlight_default_minus_depth2": highlight_stats,
        "shallower_beats_default": shallower,
        **numbers_extra,
    }


def timing_checks():
    """Evaluation/runtime/timing_checks.py, the benchmark's own read-only validator."""
    import importlib.util

    path = ROOT / "Evaluation/runtime/timing_checks.py"
    spec = importlib.util.spec_from_file_location("timing_checks", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def runtime(numbers: dict) -> None:
    path = RESULTS / "runtime"
    runs = sorted(path.glob("*/repeats.csv"), key=lambda p: p.stat().st_mtime)
    if not runs:
        return
    if not (runs[-1].parent / "provenance.json").exists():
        return  # benchmark not finished
    checks = timing_checks()
    if checks.check_run(runs[-1].parent, checks.expected_cells(ROOT)):
        return  # incomplete, torn or dirty benchmark: not reported
    raw = pd.read_csv(runs[-1])
    meta = json.loads((runs[-1].parent / "provenance.json").read_text())
    cell = (
        raw.groupby(["dataset", "scene", "long_side", "method"])
        .agg(
            mean_s=("seconds", "mean"),
            sd_s=("seconds", lambda v: v.std(ddof=1)),
            megapixels=("megapixels", "first"),
        )
        .reset_index()
    )
    cell["s_per_mp"] = cell["mean_s"] / cell["megapixels"]
    sizes = raw.groupby(["scene", "long_side"])[["height", "width"]].first().max(axis=1)
    cell["actual_long_side"] = [sizes[(r.scene, r.long_side)] for r in cell.itertuples()]
    cell["cap"] = cell["long_side"]
    cell["long_side"] = cell["actual_long_side"]  # group by what was actually timed
    g = (
        cell.groupby(["dataset", "long_side", "method"])
        .agg(
            seconds=("mean_s", "mean"),
            sd_over_scenes=("mean_s", lambda v: v.std(ddof=1)),
            repeat_sd=("sd_s", "mean"),
            per_mp=("s_per_mp", "mean"),
            scenes=("scene", "nunique"),
        )
        .reset_index()
    )
    lines = [
        "## In plain words",
        "",
        "Wall time of one fusion call (inputs already in memory, no file I/O), one process "
        "with one numerical thread, after one warm-up call; five timed repeats per scene. "
        "Seconds is the mean over scenes of each scene's mean; the repeat SD is the mean "
        "within-scene sample SD (timing noise); the scene SD shows how cost varies with "
        "content. Raw repeats: `" + runs[-1].relative_to(ROOT).as_posix() + "`.",
        "",
        f"Machine: {meta['environment']['cpu']}; CPU load before/after: "
        f"{meta['load_before']}% / {meta['load_after']}%; "
        f"{meta['cells_finished']}/{meta['cells_expected']} cells.",
        "",
        "| Dataset | Long side (px) | Method | Seconds | SD over scenes | Repeat SD "
        "| Seconds per MP | Scenes |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for _, r in g.iterrows():
        lines.append(
            f"| {r['dataset']} | {r['long_side']} | {r['method']} | {r['seconds']:.3f} | "
            f"{r['sd_over_scenes']:.3f} | {r['repeat_sd']:.4f} | {r['per_mp']:.3f} | "
            f"{r['scenes']} |"
        )
    write_report("runtime", "CO7: runtime", lines)
    numbers["runtime"] = {
        "table": {
            f"{r['dataset']}_{r['long_side']}_{r['method']}": r.to_dict() for _, r in g.iterrows()
        },
        "load": [meta["load_before"], meta["load_after"]],
    }


def validation(numbers: dict) -> None:
    runs = sorted(
        (RESULTS / "validation").glob("*/provenance.json"), key=lambda p: p.stat().st_mtime
    )
    if runs:
        numbers["validation"] = json.loads(runs[-1].read_text())["decisions"]


def difficulty(numbers: dict) -> bool:
    """The proposal's capture-difficulty ramp: separate panels, each with its own metric.

    A figure only (no numbers of its own), so it reports whether it was drawn."""
    if not all(k in numbers for k in ("static", "misalignment", "dynamic")):
        return False
    st, mis, dyn = numbers["static"], numbers["misalignment"], numbers["dynamic"]
    newline = chr(10)
    panels = [
        (f"Aligned static{newline}(MEFB, MEF-SSIM)", {m: st["means"][m]["mean"] for m in METHODS}),
        (
            f"4 px misaligned, raw{newline}(MEF-SSIM vs clean)",
            {m: mis["table"][f"{m}/raw"]["t4"] for m in METHODS},
        ),
        (
            f"4 px misaligned, ECC{newline}(MEF-SSIM vs clean)",
            {m: mis["table"][f"{m}/ecc"]["t4"] for m in METHODS},
        ),
        (
            f"Moving objects{newline}(DeghostingIQA, MEF-SSIMd)",
            {m: dyn["means"][m]["mean"] for m in METHODS},
        ),
    ]
    fig, axes = plt.subplots(1, 4, figsize=(9.5, 2.8), layout="constrained")
    for ax, (title, values) in zip(axes, panels, strict=True):
        for i, m in enumerate(METHODS):
            label, colour, marker = STYLE[m]
            # dots, not bars: the axis does not start at zero
            ax.plot(
                [i],
                [values[m]],
                marker=marker,
                color=colour,
                markersize=9,
                linestyle="none",
                label=label,
            )
            ax.text(i, values[m] + 0.012, f"{values[m]:.3f}", ha="center", fontsize=7)
        ax.set_ylim(0.7, 1.0)
        ax.set_xlim(-0.6, 2.6)
        ax.set_xticks([])
        ax.set_title(title, fontsize=8, loc="left")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncol=3, fontsize=7)
    fig.suptitle(
        "Capture difficulty: each panel uses its own metric (not one scale)",
        fontsize=9,
        x=0.01,
        ha="left",
    )
    save_figure(fig, "analysis", "difficulty.png")
    return True


def main() -> None:
    numbers = {}
    for step in (
        validation,
        static,
        misalignment,
        dynamic,
        exposure,
        ablation,
        runtime,
        difficulty,
    ):
        drawn = step(numbers)  # only the figure-only step returns a value
        done = step.__name__ in numbers or drawn
        print(f"{step.__name__}: {'done' if done else 'no complete run'}", flush=True)
    NUMBERS.parent.mkdir(parents=True, exist_ok=True)
    NUMBERS.write_text(json.dumps(numbers, indent=1, default=float) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
