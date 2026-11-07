"""Helpers shared by the study modules."""

import json
from functools import cache

from mef.experiments.provenance import REPO


@cache
def study_crops(dataset: str) -> dict:
    """Input-only evaluation crops in the study's own geometry (Evaluation/manifests/study_crops.json)."""
    data = json.loads((REPO / "Evaluation/manifests" / "study_crops.json").read_text(encoding="utf-8"))
    return data[dataset]


def method_params(config: dict, method: str) -> dict:
    return dict(config.get("params", {}).get(method, {}))
