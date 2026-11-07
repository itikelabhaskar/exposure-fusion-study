"""Propose the SICE subset for M7 (decision D3) from Evaluation/manifests/sice.json.

    uv run python scripts/select_sice_subset.py [--count 30] [--seed 20261108]

The criteria are fixed here, before any fusion result exists (PROTOCOL.md section 7), and
copied verbatim into Evaluation/manifests/sice_subset.json. The output is a PROPOSAL: it becomes
the D3 decision only when the team signs it off in PROTOCOL.md.

Eligibility (all must hold):
  1. a reference image exists and every exposure has the same size;
  2. K >= 7 exposures: Cai et al. 2018 III-B shot indoor scenes on a tripod with 7-18
     exposures and outdoor ones handheld in bracket mode with 3-5. K >= 7 is only a
     candidate filter: the distributed archive does not record capture conditions, and
     the selected sample contains outdoor scenes too (corrected 2026-11-12; the selection
     itself is unchanged);
  3. max_adjacent_shift_px <= 8 (no gross misalignment at the 1/8-scale screen);
  4. the bracket covers the scene: highlights survive in the darkest exposure (<= 1%
     near-white pixels) and shadows in the brightest (<= 1% near-black), so every
     region is well exposed in some image;
  5. the ends are genuinely under- and over-exposed: darkest mean luma <= 0.15,
     brightest >= 0.70.
  Clipping shares and means come from the 1/8-scale decode in Evaluation/manifests/sice.json.
  Criteria 4-5 replaced "darkest mean <= 0.10 and brightest >= 0.90" on 2026-11-08,
  before any fusion ran: a brightest exposure with mean luma >= 0.90 is almost entirely
  blown out, so that rule kept only 58 of 589 scenes and 1 from Part 2.
Selection: a seeded uniform sample of `count` eligible scenes (default 30, a margin over
the >= 20 promised in CO4 in case some fail later checks); seeded sampling over scene ids
stands in for "varied content" without looking at the images.

Exposure sets per scene (indices into the darkest-first exposure list):
  five  = round(linspace(0, K-1, 5));  three = five[0, 2, 4];  two = five[0, 4]
  (nested: two < three < five, so count is the only thing that changes),
  close = three consecutive exposures centred on the median index (narrow span), for the
  selection study against `three` (wide span, same count).
Crops are input-only (mef.data.crops), computed on the 1/8-scale decode and stored as
fractions of image height/width so they hold at whatever resolution D4 fixes.
"""

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Code"))
sys.path.insert(0, str(ROOT / "scripts"))

from build_manifests import TODAY, read_reduced  # noqa: E402

from mef.data.crops import select_crops  # noqa: E402
from mef.data.manifest import Manifest, load_manifest, save_manifest  # noqa: E402

CRITERIA = {
    "min_k": 7,
    "max_adjacent_shift_px": 8.0,
    "max_darkest_pct_near_white": 1.0,
    "max_brightest_pct_near_black": 1.0,
    "max_darkest_mean_luma": 0.15,
    "min_brightest_mean_luma": 0.70,
}


def eligible(scene) -> bool:
    x = scene.extras
    dark, bright = scene.exposures[0].meta, scene.exposures[-1].meta
    return (
        "reference" in x
        and x["sizes_agree"]
        and x["k"] >= CRITERIA["min_k"]
        and x["max_adjacent_shift_px"] <= CRITERIA["max_adjacent_shift_px"]
        and dark["pct_near_white"] <= CRITERIA["max_darkest_pct_near_white"]
        and bright["pct_near_black"] <= CRITERIA["max_brightest_pct_near_black"]
        and dark["mean_luma"] <= CRITERIA["max_darkest_mean_luma"]
        and bright["mean_luma"] >= CRITERIA["min_brightest_mean_luma"]
    )


def exposure_sets(k: int) -> dict[str, list[int]]:
    five = [int(round(v)) for v in np.linspace(0, k - 1, 5)]
    mid = (k - 1) // 2
    return {
        "five": five,
        "three": [five[0], five[2], five[4]],
        "two": [five[0], five[4]],
        "close": [mid - 1, mid, mid + 1],
    }


def fractional_crops(scene) -> dict:
    small = [read_reduced(ROOT / e.path) for e in scene.exposures]
    stack = np.stack([np.repeat(y[..., None], 3, axis=2) for y in small])
    h, w = small[0].shape
    size = max(16, round(0.125 * max(h, w)))
    crops = select_crops(stack, size=size)
    return {
        kind: {
            "y": round(c["y"] / h, 5),
            "x": round(c["x"] / w, 5),
            "h": round(c["size"] / h, 5),
            "w": round(c["size"] / w, 5),
            "informative": c["informative"],
        }
        for kind, c in crops.items()
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=30)
    parser.add_argument("--seed", type=int, default=20261108)
    args = parser.parse_args()
    candidates = load_manifest("sice")
    pool = [s for s in candidates.scenes if eligible(s)]
    if len(pool) < args.count:
        raise SystemExit(f"only {len(pool)} eligible scenes for {args.count} requested")
    rng = np.random.default_rng(args.seed)
    picked = sorted(rng.choice(len(pool), size=args.count, replace=False))
    chosen = []
    for i in picked:
        scene = pool[i]
        extras = dict(scene.extras)
        extras["exposure_sets"] = exposure_sets(scene.k)
        extras["crops_fractional"] = fractional_crops(scene)
        chosen.append(type(scene)(scene.id, scene.width, scene.height, scene.exposures, extras))
        print(f"picked {scene.id} K={scene.k}")
    by_k, by_part = {}, {}
    for s in pool:
        by_k[s.k] = by_k.get(s.k, 0) + 1
        by_part[s.extras["part"]] = by_part.get(s.extras["part"], 0) + 1
    notes = [
        "PROPOSED D3 subset; becomes the decision only once recorded in PROTOCOL.md.",
        f"Criteria (scripts/select_sice_subset.py docstring): {CRITERIA}.",
        f"Eligible scenes: {len(pool)} of {len(candidates.scenes)}; "
        f"by K: {dict(sorted(by_k.items()))}; by part: {dict(sorted(by_part.items()))}.",
        f"Sampled {args.count} with numpy default_rng({args.seed}).",
        "References were chosen by viewers from 13 methods including Mertens09 and SPD-MEF "
        "(Cai et al. 2018 III-C): PSNR/SSIM against them measure agreement with that "
        "choice, not ground truth.",
    ]
    source = dict(candidates.source)
    source.update({"selected": TODAY, "criteria": CRITERIA, "seed": args.seed})
    subset = Manifest("SICE subset (proposed D3)", source, tuple(chosen), tuple(notes))
    save_manifest(subset, ROOT / "Evaluation/manifests/sice_subset.json")
    print(f"wrote Evaluation/manifests/sice_subset.json: {len(chosen)} of {len(pool)} eligible")


if __name__ == "__main__":
    main()
