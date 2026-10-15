"""Study definitions: grids are complete and deduplicated, selections follow the ranks."""

import numpy as np
import pytest

from mef.experiments.studies import ablation, exposure, misalignment


def test_misalignment_grid_counts_and_zero_handling():
    config = {
        "perturbation": {
            "translations": [0.0, 0.25, 0.5, 1.0, 2.0, 4.0],
            "rotations": [0.0, 0.1, 0.25, 0.5, 1.0],
            "seeds": [1701, 1702, 1703],
        }
    }
    conditions = misalignment.conditions(config)
    ids = [misalignment.condition_id(c) for c in conditions]
    assert len(ids) == len(set(ids)) == 116  # 2 zero + 3 x (2 zero + 9 x 4 arms)
    zero = [c for c in conditions if c["kind"] == "none"]
    assert sorted({c["arm"] for c in zero if c["seed"] is None}) == ["control", "raw"]
    assert sum(c["arm"] == "ecc" for c in zero) == 3  # registration still runs at zero


def test_support_measures_correction_displacement():
    shift = np.array([[1.0, 0, 3.0], [0, 1.0, -4.0]])
    assert misalignment._support(shift, (100, 120), 24) == pytest.approx(5.0)
    assert misalignment._support(np.eye(2, 3), (100, 120), 24) == 0.0


def test_ablation_grid_is_deduplicated():
    grid = ablation.grid((683, 1024))  # default depth floor(log2(683)) = 9 levels
    labels = [label for label, _ in grid]
    assert len(labels) == len(set(labels)) == 7 + 26 + 8
    params = [tuple(sorted(p.items())) for _, p in grid]
    assert len(params) == len(set(params))
    assert (
        "cues-cse",
        {"contrast_weight": 1.0, "saturation_weight": 1.0, "exposure_weight": 1.0},
    ) in grid


def test_exposure_selections_follow_the_rank_definitions():
    sets = {"five": [0, 2, 3, 5, 7], "three": [0, 3, 7], "two": [0, 7], "close": [2, 3, 4]}
    chosen = exposure.selections(sets)
    assert chosen["dark"] == [0, 2, 3] and chosen["bright"] == [3, 5, 7]
    assert chosen["close"] == [2, 3, 4]
    with pytest.raises(ValueError):
        exposure.selections({**sets, "three": [0, 2, 7]})


def test_shake_grid_and_tasks_follow_the_committed_config():
    import tomllib

    from mef.experiments.provenance import REPO
    from mef.experiments.studies import shake

    config = tomllib.loads((REPO / "configs" / "shake.toml").read_text(encoding="utf-8"))
    conditions = shake.conditions(config)
    ids = [misalignment.condition_id(c) for c in conditions]
    assert len(ids) == len(set(ids)) == 15  # clean + 2 registered zeros + 4 magnitudes x 3 arms
    assert [c["arm"] for c in conditions if c["seed"] is None] == ["raw"]
    assert {c["arm"] for c in conditions if c["kind"] == "none" and c["seed"]} == {"ecc", "sift"}
    tasks = shake.tasks(config)
    assert len(tasks) == 20
    assert sum(len(t["cases"]) for t in tasks) == 600
    case = tasks[0]["cases"][0]
    assert case["targets"] == [{"name": "clean", "metric": "mef_ssimd"}]


def test_registered_arm_records_every_moved_exposure():
    rng = np.random.default_rng(0)
    base = rng.random((96, 112, 3)).astype(np.float32)
    clean = np.stack([base * 0.6, base * 0.8, base])
    condition = {"kind": "translation", "magnitude": 2.0, "seed": 1701, "arm": "sift"}
    _, info, _ = misalignment._prepare(clean, condition, 1, 24, clean.shape[1:3])
    assert sorted(info["registration_per_exposure"]) == ["0", "2"]
    assert info["registration"] == info["registration_per_exposure"]["2"]
