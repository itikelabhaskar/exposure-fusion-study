"""The PROTOCOL.md D8 statistics used by every study report (Evaluation/analysis/analyze.py)."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SPEC = importlib.util.spec_from_file_location(
    "analyze", Path(__file__).resolve().parents[2] / "Evaluation" / "analysis" / "analyze.py"
)
analyze = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(analyze)


def test_paired_statistics_on_known_differences():
    a = pd.Series([0.9, 0.8, 0.7, 0.6, 0.5], index=list("abcde"))
    b = a - pd.Series([0.1, 0.1, 0.00005, -0.1, 0.2], index=list("abcde"))
    s = analyze.paired(a, b)
    assert s["n"] == 5
    assert s["mean_diff"] == pytest.approx(0.06001)
    assert (s["wins"], s["ties"], s["losses"]) == (3, 1, 1)  # |d| <= 1e-4 is a tie
    assert s["ci_low"] <= s["mean_diff"] <= s["ci_high"]
    assert s == analyze.paired(a, b)  # seeded bootstrap is deterministic


def test_paired_uses_only_units_present_in_both():
    a = pd.Series([1.0, 2.0, np.nan], index=["x", "y", "z"])
    b = pd.Series([0.5, 1.0, 3.0, 4.0], index=["x", "y", "z", "w"])
    assert analyze.paired(a, b)["n"] == 2


def test_slugged_contrast_keys_are_latex_friendly():
    out = analyze.slugged([("SPD baseline - Mertens (primary)", {"n": 3})])
    assert list(out) == ["spd_baseline_mertens_primary"]
    assert out["spd_baseline_mertens_primary"]["label"] == "SPD baseline - Mertens (primary)"
