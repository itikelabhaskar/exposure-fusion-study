# ruff: noqa: E501
"""Choose a fusion method from the inputs alone: detect motion, then Mertens or robust SPD-MEF.

  uv run python scripts/method_choice.py

Motion score of a bracket (inputs only, no fusion):
  1. sort the exposures by mean brightness and take each neighbouring pair;
  2. histogram-match the darker one to the brighter one (so exposure differences cancel);
  3. per pixel, the structure correlation rho = (cov + C) / (sd_a * sd_b + C) over a 15x15
     window, the structure term of SSIM;
  4. keep only pixels that are textured and well exposed in both (local means in
     [0.04, 0.96], local sd > 0.02): clipped or flat regions say nothing about motion;
  5. pair score = share of kept pixels with rho < 0.5 (structurally dissimilar);
     scene score = the largest pair score.
Images are reduced to a 768 px long side first. A cut on the score is chosen on the 150
study scenes (largest balanced accuracy, leave-one-scene-out), then applied unchanged to 50
two-exposure brackets outside MEFB (20 moving scenes cut to darkest + brightest, 30 SICE
pairs). Routing: score below the cut -> Mertens, else robust SPD-MEF; each scene is scored
with its dataset's study metric (MEF-SSIM static, MEF-SSIMd moving).

Writes Evaluation/method_choice/numbers.json and REPORT.md.
"""

import csv
import json
import statistics
from pathlib import Path

import cv2
import numpy as np

from mef.align import perturb, registration

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Evaluation" / "method_choice"
MAN = ROOT / "Evaluation" / "manifests"
WIN, C, RHO, LONG = 15, 1e-4, 0.5, 768


P = {"register": True, "sd": 0.02, "area": 0.005, "blur": 0.0, "lo": 0.04, "hi": 0.96, "border": 16}


def rgb(path: Path) -> np.ndarray:
    im = cv2.imread(str(ROOT / path), cv2.IMREAD_COLOR)
    if im is None:
        raise FileNotFoundError(path)
    im = cv2.cvtColor(im, cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    s = LONG / max(im.shape[:2])
    return cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else im


def to_grey(im: np.ndarray) -> np.ndarray:
    g = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY)
    return cv2.GaussianBlur(g, (0, 0), P["blur"]) if P["blur"] else g


def match(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Histogram-match a to b (256 levels)."""
    ai, bi = np.round(a * 255).astype(int), np.round(b * 255).astype(int)
    ca = np.cumsum(np.bincount(ai.ravel(), minlength=256)) / ai.size
    cb = np.cumsum(np.bincount(bi.ravel(), minlength=256)) / bi.size
    return (np.searchsorted(cb, ca).clip(0, 255)[ai] / 255).astype(np.float32)


def pair_score(a_rgb: np.ndarray, b_rgb: np.ndarray) -> tuple[float, float]:
    """a darker, b brighter. Register a to b with SIFT + RANSAC first (camera shake is
    removed before looking for motion, as our misalignment study recommends)."""
    if P["register"]:
        res = registration.estimate(b_rgb, a_rgb, method="sift", preprocessing="equalized", seed=0)
        if res["converged"]:
            a_rgb = np.clip(perturb.warp(a_rgb, np.asarray(res["matrix"])), 0, 1)
    a, b = to_grey(a_rgb), to_grey(b_rgb)
    box = lambda x: cv2.blur(x, (WIN, WIN), borderType=cv2.BORDER_REFLECT)  # noqa: E731
    ma0, mb = box(a), box(b)
    a2 = match(a, b)
    ma = box(a2)
    va = np.maximum(box(a2 * a2) - ma * ma, 0)
    vb = np.maximum(box(b * b) - mb * mb, 0)
    cov = box(a2 * b) - ma * mb
    rho = (cov + C) / (np.sqrt(va * vb) + C)
    lo, hi, sd = P["lo"], P["hi"], P["sd"]
    keep = (ma0 > lo) & (ma0 < hi) & (mb > lo) & (mb < hi) & (np.sqrt(va) > sd) & (np.sqrt(vb) > sd)
    m = P["border"]
    keep[:m], keep[-m:], keep[:, :m], keep[:, -m:] = False, False, False, False
    share = float(keep.mean())
    return (float((rho[keep] < RHO).mean()) if share > P["area"] else 0.0), share


def motion_map(paths: list[Path], out: Path) -> float:
    """Picture of the most dissimilar neighbouring pair: brighter exposure in grey, red where
    the structure disagrees (rho < 0.5), dimmed where the pixel is not compared."""
    ims = sorted((rgb(p) for p in paths), key=lambda g: float(g.mean()))
    best = max(range(len(ims) - 1), key=lambda i: pair_score(ims[i], ims[i + 1])[0])
    a_rgb, b_rgb = ims[best], ims[best + 1]
    res = registration.estimate(b_rgb, a_rgb, method="sift", preprocessing="equalized", seed=0)
    if res["converged"]:
        a_rgb = np.clip(perturb.warp(a_rgb, np.asarray(res["matrix"])), 0, 1)
    a, b = to_grey(a_rgb), to_grey(b_rgb)
    box = lambda x: cv2.blur(x, (WIN, WIN), borderType=cv2.BORDER_REFLECT)  # noqa: E731
    ma0, mb, a2 = box(a), box(b), match(a, b)
    ma = box(a2)
    va, vb = np.maximum(box(a2 * a2) - ma * ma, 0), np.maximum(box(b * b) - mb * mb, 0)
    rho = (box(a2 * b) - ma * mb + C) / (np.sqrt(va * vb) + C)
    keep = (
        (ma0 > P["lo"])
        & (ma0 < P["hi"])
        & (mb > P["lo"])
        & (mb < P["hi"])
        & (np.sqrt(va) > P["sd"])
        & (np.sqrt(vb) > P["sd"])
    )
    vis = np.repeat(b[..., None], 3, axis=-1) * np.where(keep, 0.85, 0.35)[..., None]
    vis[keep & (rho < RHO)] = (0.9, 0.1, 0.1)
    cv2.imwrite(str(out), cv2.cvtColor(np.round(vis * 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
    return pair_score(ims[best], ims[best + 1])[0]


def scene_score(paths: list[Path]) -> dict:
    ims = sorted((rgb(p) for p in paths), key=lambda g: float(g.mean()))
    pairs = [pair_score(ims[i], ims[i + 1]) for i in range(len(ims) - 1)]
    return {
        "score": max(p[0] for p in pairs),
        "pairs": [round(p[0], 4) for p in pairs],
        "valid": [round(p[1], 3) for p in pairs],
    }


def manifest(name: str) -> list[dict]:
    return json.loads((MAN / f"{name}.json").read_text())["scenes"]


def scores() -> dict:
    """Per-scene study scores: MEFB static (MEF-SSIM), SICE five exposures (MEF-SSIM, common
    target), DeghostingIQA (MEF-SSIMd)."""
    out = {"mefb": {}, "sice": {}, "deghostingiqa": {}}
    for r in csv.DictReader(open(ROOT / "Evaluation/static/scores.csv")):
        out["mefb"][r["scene"]] = {
            m: float(r[m]) for m in ("mertens", "spd_baseline", "spd_robust")
        }
    for r in csv.DictReader(open(ROOT / "Evaluation/exposure/case-scores.csv")):
        scene, sel, m = r["case"].split("--")
        if sel == "five" and r["target"] == "common" and r["score"]:
            out["sice"].setdefault(scene, {})[m] = float(r["score"])
    for r in csv.DictReader(open(ROOT / "Evaluation/dynamic/case-scores.csv")):
        scene, m = r["case"].split("--")
        if m in ("mertens", "spd_baseline", "spd_robust") and r["score"]:
            out["deghostingiqa"].setdefault(scene, {})[m] = float(r["score"])
    return out


def best_cut(rows: list[dict]) -> float:
    vals = sorted({r["score"] for r in rows})
    cands = [(vals[i] + vals[i + 1]) / 2 for i in range(len(vals) - 1)] or [vals[0]]

    def bacc(c):
        mov = [r for r in rows if r["moving"]]
        sta = [r for r in rows if not r["moving"]]
        return 0.5 * (
            sum(r["score"] >= c for r in mov) / len(mov)
            + sum(r["score"] < c for r in sta) / len(sta)
        )

    return max(cands, key=lambda c: (bacc(c), -abs(c - 0.05)))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for ds, man, moving in (
        ("mefb", "mefb", False),
        ("sice", "sice_study", False),
        ("deghostingiqa", "deghostingiqa_study", True),
    ):
        for sc in manifest(man):
            if ds == "sice":
                sel = sc["extras"]["exposure_sets"]["five"]
                paths = [sc["exposures"][i]["path"] for i in sel]
            else:
                paths = [e["path"] for e in sc["exposures"]]
            rows.append(
                {
                    "dataset": ds,
                    "scene": sc["id"],
                    "moving": moving,
                    "k": len(paths),
                    **scene_score(paths),
                }
            )
            print(ds, sc["id"], round(rows[-1]["score"], 4), flush=True)
    extra = []
    for sc in manifest("deghostingiqa_study"):
        by = sorted(sc["exposures"], key=lambda e: e["mean_luma"])
        extra.append(
            {
                "dataset": "deghostingiqa_two",
                "scene": sc["id"],
                "moving": True,
                "k": 2,
                **scene_score([by[0]["path"], by[-1]["path"]]),
            }
        )
    for sc in manifest("sice_study"):
        sel = sc["extras"]["exposure_sets"]["two"]
        extra.append(
            {
                "dataset": "sice_two",
                "scene": sc["id"],
                "moving": False,
                "k": 2,
                **scene_score([sc["exposures"][i]["path"] for i in sel]),
            }
        )

    # leave-one-scene-out decisions on the 150, and the cut on all 150
    loo = []
    for i, r in enumerate(rows):
        c = best_cut(rows[:i] + rows[i + 1 :])
        loo.append(r["score"] >= c)
    cut = best_cut(rows)

    def confusion(rs, pred):
        return {
            "moving_detected": sum(p and r["moving"] for r, p in zip(rs, pred, strict=True)),
            "moving_total": sum(r["moving"] for r in rs),
            "static_detected": sum(
                (not p) and (not r["moving"]) for r, p in zip(rs, pred, strict=True)
            ),
            "static_total": sum(not r["moving"] for r in rs),
        }

    by_ds = {}
    for ds in ("mefb", "sice", "deghostingiqa"):
        part = [(r, p) for r, p in zip(rows, loo, strict=True) if r["dataset"] == ds]
        by_ds[ds] = {
            "n": len(part),
            "routed_robust": sum(p for _, p in part),
            "score_median": statistics.median(r["score"] for r, _ in part),
            "score_max": max(r["score"] for r, _ in part),
            "score_min": min(r["score"] for r, _ in part),
        }
    for ds in ("deghostingiqa_two", "sice_two"):
        part = [r for r in extra if r["dataset"] == ds]
        by_ds[ds] = {
            "n": len(part),
            "routed_robust": sum(r["score"] >= cut for r in part),
            "score_median": statistics.median(r["score"] for r in part),
            "score_max": max(r["score"] for r in part),
            "score_min": min(r["score"] for r in part),
        }

    # quality of the routed choice (leave-one-out decisions) against fixed choices
    sc = scores()
    quality = {}
    for ds in ("mefb", "sice", "deghostingiqa"):
        part = [
            (r, p)
            for r, p in zip(rows, loo, strict=True)
            if r["dataset"] == ds and r["scene"] in sc[ds]
        ]
        pick = lambda r, p, ds=ds: sc[ds][r["scene"]]["spd_robust" if p else "mertens"]  # noqa: E731
        quality[ds] = {
            "n": len(part),
            "routed": statistics.fmean(pick(r, p) for r, p in part),
            **{
                m: statistics.fmean(sc[ds][r["scene"]][m] for r, _ in part)
                for m in ("mertens", "spd_baseline", "spd_robust")
            },
        }

    res = {
        "cut": cut,
        "rho_threshold": RHO,
        "window": WIN,
        "long_side": LONG,
        "loo_150": confusion(rows, loo),
        "fixed_cut_150": confusion(rows, [r["score"] >= cut for r in rows]),
        "two_exposure_transfer": confusion(extra, [r["score"] >= cut for r in extra]),
        "by_dataset": by_ds,
        "quality": quality,
        "scenes": rows + extra,
    }
    figs = ROOT / "Project Report" / "presentation" / "assets"
    examples = {}
    for _ds, man, sid in (
        ("deghostingiqa", "deghostingiqa_study", "Campus"),
        ("mefb", "mefb", "TreyRatcliff"),
        ("mefb", "mefb", "Venice"),
    ):
        scn = next(x for x in manifest(man) if x["id"] == sid)
        examples[sid] = motion_map(
            [e["path"] for e in scn["exposures"]], figs / f"motion_map_{sid}.png"
        )
    res["examples"] = examples
    timing = {}
    for f in (ROOT / "results/explore/explorer").glob("*/*/*/result.json"):
        r = json.loads(f.read_text())
        if "fusion_seconds" in r and r.get("size"):
            timing.setdefault(f"{f.parts[-4]}/{r['method']}", []).append(r["fusion_seconds"])
    res["matlab_seconds_median"] = {k: statistics.median(v) for k, v in sorted(timing.items())}
    res["matlab_scenes"] = {k: len(v) for k, v in sorted(timing.items())}
    (OUT / "numbers.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != "scenes"}, indent=1))


if __name__ == "__main__":
    main()
