"""Numbers and figures for the extension analyses (failures, motion, metric trust).

    uv run python scripts/analyze_extensions.py

Reads the MATLAB explorer results (results/explore/explorer/, scripts/explore.py), the
manifests (MOS, alignment screen) and writes:
- results/explore/analysis.json  every number the notes in Project Report/analysis/ quote;
- Project Report/analysis/figures/*.png     the figures those notes and the deck use.
Statistics are descriptive: Spearman rank correlations with their p-values, means,
counts. No result here feeds back into the fusion.
"""

import json
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "results" / "explore" / "explorer"
FIG = ROOT / "Project Report" / "analysis" / "figures"
METHODS = ("mertens", "spd_baseline", "spd_robust")
COL = {"mertens": "#2f62b0", "spd_baseline": "#c27a1e", "spd_robust": "#23855f", "grey": "#9aa0aa"}
LABEL = {"mertens": "Mertens", "spd_baseline": "SPD-MEF baseline", "spd_robust": "SPD-MEF robust"}
PRIMARY = {"mefb": "mef_ssim", "sice": "mef_ssim", "deghostingiqa": "mef_ssimd"}
MANIFEST = {"mefb": "mefb", "sice": "sice_study", "deghostingiqa": "deghostingiqa_study"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
    "axes.spines.right": False, "axes.edgecolor": "#b9bcc2", "axes.labelcolor": "#3c4049",
    "xtick.color": "#6b707b", "ytick.color": "#6b707b", "axes.titlesize": 11,
    "axes.titleweight": "bold", "figure.dpi": 150, "savefig.bbox": "tight",
})


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def rho(x, y) -> dict:
    pairs = [(a, b) for a, b in zip(x, y, strict=True) if a is not None and b is not None]
    if len(pairs) < 5:
        return {"n": len(pairs), "rho": None, "p": None}
    r = spearmanr([a for a, _ in pairs], [b for _, b in pairs])
    return {"n": len(pairs), "rho": round(float(r.statistic), 3), "p": float(r.pvalue)}


def scenes(dataset: str) -> list[dict]:
    manifest = load(ROOT / "Evaluation/manifests" / f"{MANIFEST[dataset]}.json")
    screen = {e["id"]: e for e in (load(ROOT / "Evaluation/manifests" / "misalignment_scenes.json") or {}).get("evidence", [])}
    out = []
    for sc in manifest["scenes"]:
        folder = RUN / dataset / sc["id"]
        inputs = load(folder / "inputs" / "result.json")
        results = {m: load(folder / m / "result.json") for m in METHODS}
        if not inputs or not all(r and "scores" in r for r in results.values()):
            continue
        robust = results["spd_robust"].get("steps") or {}
        fr, ref = robust.get("rejected_fraction", []), robust.get("reference_index")
        others = [v for i, v in enumerate(fr) if i != ref]
        luma = inputs["mean_luma"] if isinstance(inputs["mean_luma"], list) else [inputs["mean_luma"]]
        e = screen.get(sc["id"], {}) if dataset == "mefb" else {}
        published = {}
        for name, entry in sc.get("extras", {}).get("fused", {}).items():
            r = load(folder / "published" / name / "result.json")
            if r and r.get("scores"):
                published[name] = {**r["scores"], "mos": entry.get("mos")}
        out.append({
            "id": sc["id"],
            "k": len(luma),
            "luma": luma,
            "spread": max(luma) - min(luma),
            "scores": {m: results[m]["scores"] for m in METHODS},
            "primary": {m: results[m]["scores"].get(PRIMARY[dataset]) for m in METHODS},
            "diag": {m: results[m].get("diagnostics", {}) for m in METHODS},
            "seconds": {m: results[m].get("fusion_seconds") for m in METHODS},
            "rejected": statistics.fmean(others) if others else None,
            "reference": ref,
            "shift": e.get("intrinsic_px") if e.get("ecc_converged") and e.get("sift_converged") else None,
            "eligible": e.get("eligible"),
            "published": published,
        })
    return out


def failures(data: dict) -> dict:
    out = {}
    for dataset in ("mefb", "sice"):
        rows = data.get(dataset, [])
        if not rows:
            continue
        gap = [r["primary"]["spd_robust"] - r["primary"]["spd_baseline"] for r in rows]
        mb = [r["primary"]["spd_baseline"] - r["primary"]["mertens"] for r in rows]
        res = {
            "n": len(rows),
            "means": {m: statistics.fmean(r["primary"][m] for r in rows) for m in METHODS},
            "robust_minus_baseline": statistics.fmean(gap),
            "robust_worse_than_baseline": sum(g < 0 for g in gap),
            "baseline_minus_mertens": statistics.fmean(mb),
            "gap_vs_rejected": rho(gap, [r["rejected"] for r in rows]),
            "gap_vs_spread": rho(gap, [r["spread"] for r in rows]),
            "rejected_vs_spread": rho([r["rejected"] for r in rows], [r["spread"] for r in rows]),
            "mertens_vs_spread": rho([r["primary"]["mertens"] for r in rows], [r["spread"] for r in rows]),
            "worst": {
                m: [{"id": r["id"], "v": r["primary"][m]} for r in sorted(rows, key=lambda r: r["primary"][m])[:8]]
                for m in METHODS
            },
            "seconds": {m: statistics.fmean(r["seconds"][m] for r in rows if r["seconds"][m]) for m in METHODS},
        }
        if dataset == "mefb":
            measured = [r for r in rows if r["shift"] is not None]
            shifted = [r for r in measured if r["shift"] > 0.5]
            aligned = [r for r in measured if r["shift"] <= 0.5]
            res["gap_vs_shift"] = rho(
                [r["primary"]["spd_robust"] - r["primary"]["spd_baseline"] for r in measured],
                [r["shift"] for r in measured],
            )
            res["gap_shifted"] = statistics.fmean(r["primary"]["spd_robust"] - r["primary"]["spd_baseline"] for r in shifted) if shifted else None
            res["gap_aligned"] = statistics.fmean(r["primary"]["spd_robust"] - r["primary"]["spd_baseline"] for r in aligned) if aligned else None
            res["n_shifted"], res["n_aligned"] = len(shifted), len(aligned)
            res["rejected_shifted"] = statistics.fmean(r["rejected"] for r in shifted) if shifted else None
            res["rejected_aligned"] = statistics.fmean(r["rejected"] for r in aligned) if aligned else None
            # published SPD-MEF output (MEFB's own) vs ours: which variant does it resemble?
        out[dataset] = res
    return out


def motion(data: dict) -> dict:
    rows = data.get("deghostingiqa", [])
    if not rows:
        return {}
    gain = [r["primary"]["spd_robust"] - r["primary"]["mertens"] for r in rows]
    base = [r["primary"]["spd_robust"] - r["primary"]["spd_baseline"] for r in rows]
    static_metric = {m: [r["scores"][m].get("mef_ssim") for r in rows] for m in METHODS}
    robust_last_static = sum(
        1 for r in rows
        if r["scores"]["spd_robust"].get("mef_ssim") is not None
        and r["scores"]["spd_robust"]["mef_ssim"] < min(r["scores"]["mertens"]["mef_ssim"], r["scores"]["spd_baseline"]["mef_ssim"])
    )
    robust_first_dynamic = sum(
        1 for r in rows if r["primary"]["spd_robust"] > max(r["primary"]["mertens"], r["primary"]["spd_baseline"])
    )
    return {
        "n": len(rows),
        "means": {m: statistics.fmean(r["primary"][m] for r in rows) for m in METHODS},
        "means_mef_ssim": {m: statistics.fmean(v for v in static_metric[m] if v is not None) for m in METHODS},
        "robust_wins_vs_mertens": sum(g > 0 for g in gain),
        "robust_wins_vs_baseline": sum(g > 0 for g in base),
        "gain_vs_rejected": rho(gain, [r["rejected"] for r in rows]),
        "rejected_mean": statistics.fmean(r["rejected"] for r in rows),
        "rejected_range": [min(r["rejected"] for r in rows), max(r["rejected"] for r in rows)],
        "reference_counts": {str(i): sum(r["reference"] == i for r in rows) for i in range(6)},
        "robust_last_by_mef_ssim": robust_last_static,
        "robust_first_by_mef_ssimd": robust_first_dynamic,
        "per_scene": [
            {"id": r["id"], "k": r["k"], "rejected": r["rejected"], "reference": r["reference"],
             **{f"{m}_d": r["primary"][m] for m in METHODS},
             **{f"{m}_s": r["scores"][m].get("mef_ssim") for m in METHODS}}
            for r in rows
        ],
    }


def metric_trust(data: dict) -> dict:
    rows = data.get("deghostingiqa", [])
    within = {"mef_ssimd": [], "mef_ssim": []}
    pooled = {"mef_ssimd": ([], []), "mef_ssim": ([], [])}
    for r in rows:
        pub = r["published"]
        names = [n for n, v in pub.items() if v.get("mos") is not None]
        for metric in within:
            xs = [pub[n].get(metric) for n in names]
            ys = [pub[n]["mos"] for n in names]
            ok = [(x, y) for x, y in zip(xs, ys, strict=True) if x is not None]
            if len(ok) >= 5:
                within[metric].append(spearmanr([x for x, _ in ok], [y for _, y in ok]).statistic)
                pooled[metric][0].extend(x for x, _ in ok)
                pooled[metric][1].extend(y for _, y in ok)
    out = {}
    for metric in within:
        vals = [v for v in within[metric] if v == v]
        out[metric] = {
            "scenes": len(vals),
            "mean_within_scene_srcc": statistics.fmean(vals) if vals else None,
            "pooled": rho(*pooled[metric]),
        }
    return out


def figures(data: dict, res: dict) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    rows = data.get("mefb", [])
    if rows:
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
        for ax, key, xl in ((axes[0], "spread", "Brightness gap between the two exposures"),
                            (axes[1], "rejected", "Share of patches robust SPD replaced")):
            for r in rows:
                shifted = r["shift"] is not None and r["shift"] > 0.5
                ax.scatter(r[key], r["primary"]["spd_robust"] - r["primary"]["spd_baseline"],
                           s=22, color=COL["spd_robust"] if not shifted else "#b8433a", alpha=0.75, edgecolor="white", linewidth=0.5)
            ax.axhline(0, color="#b9bcc2", linewidth=1)
            ax.set_xlabel(xl)
        axes[0].set_ylabel("MEF-SSIM: robust − baseline")
        axes[0].scatter([], [], color=COL["spd_robust"], label="aligned or unmeasured")
        axes[0].scatter([], [], color="#b8433a", label="measured camera shift > 0.5 px")
        axes[0].legend(frameon=False, fontsize=8, loc="lower left")
        fig.suptitle("MEFB: when does robust SPD-MEF lose to its own baseline?", fontweight="bold", x=0.01, ha="left")
        fig.savefig(FIG / "mefb_robust_loss.png")
        plt.close(fig)
    rows = data.get("deghostingiqa", [])
    if rows:
        fig, ax = plt.subplots(figsize=(5.2, 3.8))
        for r in rows:
            ax.scatter(r["rejected"], r["primary"]["spd_robust"] - r["primary"]["mertens"], s=28, color=COL["spd_robust"], alpha=0.8, edgecolor="white")
        ax.set_xlabel("Share of patches robust SPD replaced")
        ax.set_ylabel("MEF-SSIMd: robust − Mertens")
        ax.set_title("DeghostingIQA: gain over Mertens", loc="left")
        fig.savefig(FIG / "dynamic_gain.png")
        plt.close(fig)
        fig, ax = plt.subplots(figsize=(5.2, 3.8))
        for m in METHODS:
            ax.scatter([r["scores"][m].get("mef_ssim") for r in rows], [r["primary"][m] for r in rows], s=26, color=COL[m], label=LABEL[m], alpha=0.85, edgecolor="white")
        ax.set_xlabel("MEF-SSIM (static metric)")
        ax.set_ylabel("MEF-SSIMd (dynamic metric)")
        ax.legend(frameon=False, fontsize=8)
        ax.set_title("Same 20 moving scenes, two metrics", loc="left")
        fig.savefig(FIG / "dynamic_two_metrics.png")
        plt.close(fig)


def main() -> None:
    data = {d: scenes(d) for d in MANIFEST}
    res = {"counts": {d: len(v) for d, v in data.items()}, "failures": failures(data), "motion": motion(data), "metric_trust": metric_trust(data)}
    figures(data, res)
    path = ROOT / "results" / "explore" / "analysis.json"
    path.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("counts",)}, indent=1))
    print(f"wrote {path.relative_to(ROOT)} and figures in {FIG.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
