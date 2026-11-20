"""Can simple image statistics choose better settings per scene? (extension analysis)

    uv run python scripts/adaptive.py [sweep-full|sweep-quick]

Not a new algorithm: a held-out test of whether a one-split rule on cheap scene features
beats the authors' fixed defaults. Everything it reads was computed in MATLAB
(scripts/explore.py): per-scene scores for each setting of the sweep, input mean
brightness, and robust SPD-MEF's share of replaced patches at default settings.

Policies, each evaluated by leave-one-scene-out (fit on every other scene, apply to the
held-out one; gains are differences in the scene's own metric, MEF-SSIM or MEF-SSIMd):
- default: the authors' setting (gain 0 by definition);
- best fixed: the single setting with the highest mean gain on the training scenes;
- rule: "if feature < cut use A else B", with feature, cut, A, B chosen on the training
  scenes (cuts at midpoints between observed values);
- oracle: the best setting for each scene, chosen with its own score (an upper bound
  no real policy can reach).
Writes results/explore/adaptive.json.
"""

import json
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPLORE = ROOT / "results" / "explore"
FEATURES = ("k", "spread", "darkest", "brightest", "rejected")
LABELS = {
    "k": "number of exposures",
    "spread": "brightness spread between darkest and brightest exposure",
    "darkest": "mean brightness of the darkest exposure",
    "brightest": "mean brightness of the brightest exposure",
    "rejected": "share of patches robust SPD-MEF replaces at default settings",
}


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def features(dataset: str, scene: str) -> dict | None:
    if dataset.endswith("_two"):  # two-exposure brackets outside MEFB (explore.py sweep-two)
        folder = EXPLORE / "sweep-two" / dataset / scene
        inputs = load(folder / "inputs" / "result.json")
        robust = load(folder / "spd_robust" / "default" / "result.json")
    else:
        folder = EXPLORE / "explorer" / dataset / scene
        inputs = load(folder / "inputs" / "result.json")
        robust = load(folder / "spd_robust" / "result.json")
    if not inputs or not robust:
        return None
    luma = inputs["mean_luma"] if isinstance(inputs["mean_luma"], list) else [inputs["mean_luma"]]
    steps = robust.get("steps") or {}
    fr, ref = steps.get("rejected_fraction", []), steps.get("reference_index")
    others = [v for i, v in enumerate(fr) if i != ref]
    return {
        "k": len(luma),
        "spread": max(luma) - min(luma),
        "darkest": min(luma),
        "brightest": max(luma),
        "rejected": statistics.fmean(others) if others else 0.0,
    }


def fit_rule(train: list[dict], values: list[str]):
    best = (0.0, None)
    for f in FEATURES:
        xs = sorted({r["x"][f] for r in train})
        cuts = [(a + b) / 2 for a, b in zip(xs, xs[1:])]
        for c in cuts:
            low = [r for r in train if r["x"][f] < c]
            high = [r for r in train if r["x"][f] >= c]
            a = max(values, key=lambda v: sum(r["gain"][v] for r in low))
            b = max(values, key=lambda v: sum(r["gain"][v] for r in high))
            total = (sum(r["gain"][a] for r in low) + sum(r["gain"][b] for r in high)) / len(train)
            if total > best[0] + 1e-12:
                best = (total, (f, c, a, b))
    return best[1]


def ci(values: list[float], seed: int = 0) -> list[float]:
    rng = random.Random(seed)
    boots = sorted(statistics.fmean(rng.choice(values) for _ in values) for _ in range(2000))
    return [boots[49], boots[1949]]


def rows_for(per_scene: dict, method: str, param: str, values: list) -> list[dict]:
    rows = []
    for dataset, methods in per_scene.items():
        labels = methods.get(method, {})
        default = labels.get("default", {})
        options = {"default": default, **{f"{param}={v}": labels.get(f"{param}={v}", {}) for v in values}}
        for scene, base in default.items():
            if not all(scene in o for o in options.values()):
                continue
            x = features(dataset, scene)
            if x is None:
                continue
            rows.append({"scene": f"{dataset}/{scene}", "dataset": dataset, "x": x,
                         "gain": {k: o[scene] - base for k, o in options.items()}})
    return rows


def analyse(per_scene: dict, method: str, param: str, values: list) -> dict | None:
    rows = rows_for(per_scene, method, param, values)
    if len(rows) < 10:
        return None
    keys = list(rows[0]["gain"])
    held = {"best_fixed": [], "rule": [], "oracle": []}
    chosen = []
    for i, r in enumerate(rows):
        train = rows[:i] + rows[i + 1:]
        fixed = max(keys, key=lambda k: sum(t["gain"][k] for t in train))
        held["best_fixed"].append(r["gain"][fixed])
        rule = fit_rule(train, keys)
        if rule is None:
            pick = "default"
        else:
            f, c, a, b = rule
            pick = a if r["x"][f] < c else b
        held["rule"].append(r["gain"][pick])
        held["oracle"].append(max(r["gain"].values()))
        chosen.append(pick)
    full_rule = fit_rule(rows, keys)
    out = {
        "method": method, "param": param, "values": keys, "scenes": len(rows),
        "datasets": {d: sum(r["dataset"] == d for r in rows) for d in {r["dataset"] for r in rows}},
        "rule_on_all": None if full_rule is None else {
            "feature": full_rule[0], "feature_label": LABELS[full_rule[0]], "cut": full_rule[1],
            "below": full_rule[2], "above": full_rule[3]},
    }
    for k, v in held.items():
        out[k] = {"mean_gain": statistics.fmean(v), "ci": ci(v), "wins": sum(g > 1e-9 for g in v),
                  "losses": sum(g < -1e-9 for g in v)}
    by = {}
    for d in out["datasets"]:
        idx = [i for i, r in enumerate(rows) if r["dataset"] == d]
        by[d] = {k: statistics.fmean(held[k][i] for i in idx) for k in held}
    out["by_dataset"] = by
    out["choices"] = {r["scene"]: c for r, c in zip(rows, chosen, strict=True)}
    return out


def summary(values: list[float]) -> dict:
    return {"mean_gain": statistics.fmean(values), "ci": ci(values), "n": len(values),
            "wins": sum(g > 1e-9 for g in values), "losses": sum(g < -1e-9 for g in values)}


def deconfound() -> dict | None:
    """In MEFB, SICE and DeghostingIQA "two exposures" and "MEFB" are the same 100 scenes, so
    a rule on the number of exposures may only recognise the benchmark. sweep-two adds 50
    two-exposure brackets outside MEFB (20 moving DeghostingIQA scenes cut to their darkest
    and brightest photo, 30 static SICE pairs). Two tests: (1) the rule fitted on the
    original 150 scenes, applied unchanged to the 50 new ones; (2) leave-one-out over all
    200 scenes, to see which rule survives once the confound is broken."""
    full, two = load(EXPLORE / "sweep_full.json"), load(EXPLORE / "sweep_two.json")
    if not full or not two:
        return None
    study = ("spd_robust", "structureThres", [0.5, 0.6, 0.7, 0.9])
    old = rows_for(full["per_scene"], *study)
    new = rows_for(two["per_scene"], *study)
    if len(old) < 10 or len(new) < 10:
        return None
    keys = list(old[0]["gain"])
    f, c, a, b = fit_rule(old, keys)
    transfer = {}
    for d in sorted({r["dataset"] for r in new}):
        part = [r for r in new if r["dataset"] == d]
        picks = [a if r["x"][f] < c else b for r in part]
        transfer[d] = {
            "rule": summary([r["gain"][p] for r, p in zip(part, picks, strict=True)]),
            "fixed_0.5": summary([r["gain"]["structureThres=0.5"] for r in part]),
            "oracle": summary([max(r["gain"].values()) for r in part]),
            "best_value_counts": {k: sum(max(r["gain"], key=r["gain"].get) == k for r in part) for k in keys},
            "rejected_default": statistics.fmean(r["x"]["rejected"] for r in part),
        }
    combined = analyse({**full["per_scene"], **two["per_scene"]}, *study)
    return {
        "rule_from_150": {"feature": f, "feature_label": LABELS[f], "cut": c, "below": a, "above": b},
        "transfer": transfer,
        "combined": combined,
        "new_scenes": {d: sum(r["dataset"] == d for r in new) for d in {r["dataset"] for r in new}},
    }


def main() -> None:
    set_name = sys.argv[1] if len(sys.argv) > 1 else "sweep-full"
    source = EXPLORE / ("sweeps.json" if set_name == "sweep-quick" else f"{set_name.replace('-', '_')}.json")
    sweeps = load(source)
    if not sweeps:
        raise SystemExit(f"no sweep summary at {source}; run scripts/explore.py summarise {set_name}")
    per_scene = sweeps["per_scene"]
    studies = [("spd_robust", "structureThres", [0.5, 0.6, 0.7, 0.9]),
               ("mertens", "sigma", [0.15, 0.3, 0.4]),
               ("mertens", "exposure", [0, 0.5])]
    if set_name == "sweep-quick":
        studies = [("spd_robust", "structureThres", [0.6, 0.7, 0.9]),
                   ("mertens", "sigma", [0.1, 0.15, 0.3, 0.4]),
                   ("mertens", "exposure", [0, 0.5, 2])]
    results = [r for r in (analyse(per_scene, *s) for s in studies) if r]
    out = {"source": source.name, "results": results}
    if set_name == "sweep-full":
        out["deconfound"] = deconfound()
        dc = out["deconfound"]
        if dc:
            print("rule fitted on 150:", dc["rule_from_150"])
            for d, v in dc["transfer"].items():
                print(f"  {d}: rule {v['rule']['mean_gain']:+.4f} {v['rule']['ci']} w/l {v['rule']['wins']}/{v['rule']['losses']}; "
                      f"0.5 {v['fixed_0.5']['mean_gain']:+.4f} w/l {v['fixed_0.5']['wins']}/{v['fixed_0.5']['losses']}; "
                      f"oracle {v['oracle']['mean_gain']:+.4f}; best {v['best_value_counts']}; rejected {v['rejected_default']:.3f}")
            cb = dc["combined"]
            print("combined 200 rule on all:", cb["rule_on_all"])
            for k in ("best_fixed", "rule", "oracle"):
                print(f"   {k:10s} {cb[k]['mean_gain']:+.4f} {cb[k]['ci']} w/l {cb[k]['wins']}/{cb[k]['losses']}")
            print("   by dataset:", {d: {k: round(x, 4) for k, x in v.items()} for d, v in cb["by_dataset"].items()})
    (EXPLORE / "adaptive.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for r in results:
        print(f"{r['method']} {r['param']} ({r['scenes']} scenes) rule on all: {r['rule_on_all']}")
        for k in ("best_fixed", "rule", "oracle"):
            v = r[k]
            print(f"   {k:10s} {v['mean_gain']:+.4f} [{v['ci'][0]:+.4f}, {v['ci'][1]:+.4f}] wins {v['wins']} losses {v['losses']}")
        print("   by dataset:", {d: {k: round(x, 4) for k, x in v.items()} for d, v in r["by_dataset"].items()})


if __name__ == "__main__":
    main()
