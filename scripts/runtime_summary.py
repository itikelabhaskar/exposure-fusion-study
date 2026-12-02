# ruff: noqa: E501
"""Every fusion timing we recorded, in one place -> Evaluation/runtime_summary/.

  uv run python scripts/runtime_summary.py

Sources (all already on disk under results/; nothing is re-run):
  A  controlled benchmark  results/runtime/<run>/repeats.csv  Python ports + OpenCV, 1 thread, 5 repeats
  B  study runs            results/<study>/<run>/cases/*.json  single_call_seconds of every fusion
  C  authors' MATLAB       results/explore/{explorer,sweep-*}/**/result.json  fusion_seconds
  D  validation            results/validation/<run>/pairs.csv  authors' MATLAB SPD-MEF on 100 MEFB pairs
  E  early checks          results/m3/comparison.json, results/m8/{fusion,registration}.json
Normalised cost = seconds / (megapixels x exposures), so datasets with different sizes and
exposure counts compare fairly. "All datasets" = mean of the per-dataset values (each
dataset weighted equally) and, separately, pooled over every scene.
"""

import csv
import json
import statistics as st
from collections import defaultdict
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
OUT = ROOT / "Evaluation" / "runtime_summary"
MAN = ROOT / "Evaluation" / "manifests"
METHODS = ("merge_mertens", "mertens", "spd_baseline", "spd_robust")
NAME = {"merge_mertens": "OpenCV Mertens", "mertens": "Mertens", "spd_baseline": "SPD-MEF baseline", "spd_robust": "SPD-MEF robust"}
DS = {"mefb": "MEFB", "sice": "SICE", "deghostingiqa": "DeghostingIQA"}


def kcount() -> dict:
    out = {}
    for man, ds in (("mefb", "mefb"), ("sice_study", "sice"), ("deghostingiqa_study", "deghostingiqa")):
        for sc in json.loads((MAN / f"{man}.json").read_text())["scenes"]:
            out[(ds, sc["id"])] = (len(sc["exposures"]), sc["height"] * sc["width"] / 1e6, sc.get("extras", {}).get("exposure_sets"))
    return out


def summarise(rows: list[dict]) -> dict:
    """rows: dataset, method, seconds, norm. Per dataset x method and the two 'all' views."""
    g = defaultdict(list)
    for r in rows:
        g[(r["dataset"], r["method"])].append(r)
    res = {}
    for (ds, m), v in g.items():
        res.setdefault(ds, {})[m] = {"n": len(v), "mean_s": st.fmean(x["seconds"] for x in v), "median_s": st.median(x["seconds"] for x in v),
                                     "s_per_mp_exposure": st.fmean(x["norm"] for x in v if x["norm"] is not None) if any(x["norm"] is not None for x in v) else None}
    allm = {}
    for m in {k[1] for k in g}:
        dsv = [res[d][m] for d in res if m in res[d]]
        pooled = [x for (d, mm), v in g.items() if mm == m for x in v]
        allm[m] = {"datasets": len(dsv), "mean_of_dataset_means_s": st.fmean(x["mean_s"] for x in dsv),
                   "mean_of_dataset_norm": st.fmean(x["s_per_mp_exposure"] for x in dsv if x["s_per_mp_exposure"] is not None) if any(x["s_per_mp_exposure"] is not None for x in dsv) else None,
                   "pooled_n": len(pooled), "pooled_mean_s": st.fmean(x["seconds"] for x in pooled)}
    res["ALL"] = allm
    return res


def source_a() -> dict:
    out = {}
    for run in sorted((R / "runtime").glob("*/repeats.csv")):
        per = defaultdict(list)
        for r in csv.DictReader(open(run)):
            per[(r["dataset"], r["scene"], r["long_side"], r["method"], int(r["k"]), float(r["megapixels"]))].append(float(r["seconds"]))
        rows = [{"dataset": k[0], "method": k[3], "seconds": st.fmean(v), "norm": st.fmean(v) / (k[5] * k[4]), "long_side": k[2]} for k, v in per.items()]
        out[run.parent.name] = {"all_sizes": summarise(rows),
                                "by_size": {f"{d}@{s}": summarise([r for r in rows if r["dataset"] == d and r["long_side"] == s])[d]
                                            for d, s in sorted({(r["dataset"], r["long_side"]) for r in rows}, key=lambda t: (t[0], int(t[1])))}}
    return out


def source_b(K: dict) -> dict:
    studies = {"static": "mefb", "dynamic": "deghostingiqa", "exposure": "sice", "misalignment": "mefb", "shake": "deghostingiqa", "ablation": None}
    out = {}
    for study, ds in studies.items():
        for run in sorted((R / study).glob(f"{study}-*")):
            rows = []
            for f in (run / "cases").glob("*.json"):
                c = json.loads(f.read_text())
                if c.get("status") != "ok" or c.get("single_call_seconds") is None:
                    continue
                m = c["method"]
                if m not in METHODS:
                    m = "mertens" if study == "ablation" else m
                d = ds
                if study == "ablation":
                    d = "sice" if c["scene"].startswith("P") and "_" in c["scene"] else "mefb"
                info = K.get((d, c["scene"]))
                k = info[0] if info else None
                if study in ("static", "misalignment"):
                    k = 2
                if study == "exposure" and info and info[2]:
                    sel = c.get("condition", {}).get("selection") or c["id"].split("--")[1]
                    k = len(info[2].get(sel, [])) or None
                try:
                    w, h = Image.open(ROOT / c["fused"]).size
                    mp = w * h / 1e6
                except Exception:
                    mp = None
                norm = c["single_call_seconds"] / (mp * k) if (mp and k) else None
                rows.append({"dataset": d, "method": m if study != "ablation" else "mertens (ablation variants)", "seconds": c["single_call_seconds"], "norm": norm})
            if rows:
                prov = json.loads((run / "provenance.json").read_text())
                env = prov.get("environment", {})
                out[f"{study}/{run.name}"] = {"machine": f"{env.get('platform', '?').split('-')[0]}, {env.get('cpu', '?')}, {env.get('logical_cpus', '?')} threads",
                                              "fusion_workers": prov.get("fusion_workers"), "summary": summarise(rows)}
    return out


def source_c(K: dict) -> dict:
    out = {}
    for set_dir in sorted((R / "explore").glob("*")):
        if not set_dir.is_dir():
            continue
        rows = []
        for f in set_dir.rglob("result.json"):
            r = json.loads(f.read_text())
            if "fusion_seconds" not in r or not r.get("size") or r.get("method") not in METHODS:
                continue
            h, w, k = r["size"]
            ds = f.relative_to(set_dir).parts[0].removesuffix("_two")
            default = not r.get("params")
            rows.append({"dataset": ds, "method": r["method"], "seconds": r["fusion_seconds"], "norm": r["fusion_seconds"] / (h * w / 1e6 * k), "default": default})
        if rows:
            out[set_dir.name] = {"defaults_only": summarise([x for x in rows if x["default"]]) if any(x["default"] for x in rows) else None,
                                 "all_settings": summarise(rows)}
    return out


def source_d(K: dict) -> dict:
    out = {}
    for run in sorted((R / "validation").glob("*/pairs.csv")):
        rows = []
        for r in csv.DictReader(open(run)):
            mp = float(r["pixels"]) / 1e6
            for m in ("spd_baseline", "spd_robust"):
                v = r.get(f"{m}_seconds_authors")
                if v:
                    rows.append({"dataset": "mefb", "method": m, "seconds": float(v), "norm": float(v) / (mp * 2)})
        if rows:
            out[run.parent.name] = summarise(rows)
    return out


def source_e() -> dict:
    out = {}
    m3 = json.loads((R / "m3/comparison.json").read_text())
    out["m3_one_scene"] = {k: m3.get("native", {}).get(k) for k in ("matlab", "octave")}
    m8 = json.loads((R / "m8/fusion.json").read_text())
    rows = m8.get("rows", [])
    reg = json.loads((R / "m8/registration.json").read_text()).get("rows", [])
    g = defaultdict(list)
    for r in reg:
        if r.get("runtime_seconds") is not None:
            g[f"{r.get('method', '?')} ({r.get('preprocessing', '?')})"].append(r["runtime_seconds"])
    out["m8_registration_seconds"] = {k: {"n": len(v), "mean_s": st.fmean(v)} for k, v in g.items()}
    g = defaultdict(list)
    for r in rows:
        if r.get("fusion_seconds") is not None:
            g[f"Mertens, arm {r.get('arm', '?')}"].append(r["fusion_seconds"])
    out["m8_fusion_seconds"] = {k: {"n": len(v), "mean_s": st.fmean(v)} for k, v in g.items()}
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    K = kcount()
    res = {"A_controlled_benchmark": source_a(), "B_study_runs": source_b(K), "C_authors_matlab": source_c(K),
           "D_validation_authors_spd": source_d(K), "E_early_checks": source_e()}
    (OUT / "numbers.json").write_text(json.dumps(res, indent=1))
    print("written", OUT / "numbers.json")


if __name__ == "__main__":
    main()
