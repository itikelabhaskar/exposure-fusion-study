"""Experiment engine on synthetic data: records, determinism, failures, summary counts."""

import json

import numpy as np
import pytest

from mef.data.io import sha256_file, write_image
from mef.data.manifest import FileEntry, Manifest, Scene, save_manifest
from mef.experiments import engine
from mef.experiments.methods import fuse, quantize


@pytest.fixture
def synthetic(tmp_path, monkeypatch):
    """A one-scene manifest of three synthetic exposures under a temporary data root."""
    monkeypatch.setenv("MEF_ROOT", str(tmp_path))
    rng = np.random.default_rng(0)
    base = rng.uniform(0.1, 0.9, (40, 48, 3)).astype(np.float32)
    entries = []
    for i, gain in enumerate((0.4, 1.0, 1.6)):
        path = tmp_path / "data" / f"e{i}.png"
        write_image(path, np.clip(base * gain, 0, 1))
        entries.append(FileEntry(f"data/e{i}.png", sha256_file(path)))
    scene = Scene("toy", 48, 40, tuple(entries))
    manifest = tmp_path / "toy.json"
    save_manifest(Manifest("toy", {}, [scene], []), manifest)
    monkeypatch.setattr(engine, "REPO", tmp_path)
    return manifest


def task(manifest, methods=("mertens", "spd_baseline")):
    return {
        "manifest": str(manifest),
        "scene": "toy",
        "crops": {"texture": {"y": 0, "x": 0, "size": 16}},
        "cases": [
            {
                "id": f"toy--{m}",
                "method": m,
                "params": {} if m != "spd_baseline" else {"patch_size": 7},
                "indices": [0, 1, 2],
                "targets": [{"name": "own", "metric": "mef_ssim", "indices": [0, 1, 2]}],
            }
            for m in methods
        ],
    }


def test_standard_task_writes_complete_deterministic_records(synthetic, tmp_path):
    run = tmp_path / "run"
    assert engine.standard_task(task(synthetic), run) == 2
    record = json.loads((run / "cases" / "toy--mertens.json").read_text())
    assert record["status"] == "ok" and record["single_call_seconds"] >= 0
    assert record["jobs"][0]["inputs"] == ["data/e0.png", "data/e1.png", "data/e2.png"]
    assert "laplacian_variance@texture" in record["diagnostics"]
    first = record["fused_sha256"]
    engine.standard_task(task(synthetic), run)  # rerun: identical pixels
    assert json.loads((run / "cases" / "toy--mertens.json").read_text())["fused_sha256"] == first


def test_failed_case_is_recorded_not_dropped(synthetic, tmp_path):
    run = tmp_path / "run"
    bad = task(synthetic, methods=("mertens",))
    bad["cases"][0]["params"] = {"contrast_weight": -1.0}  # rejected by validation
    engine.standard_task(bad, run)
    record = json.loads((run / "cases" / "toy--mertens.json").read_text())
    assert record["status"] == "error" and record["jobs"] == []
    summary = engine.summarise(run, [bad])
    assert summary["cases_failed"] == 1 and summary["cases_ok"] == 0
    assert summary["jobs_expected"] == 1 and summary["jobs_failed"] == 1
    assert not summary["complete"] or summary["jobs_valid"] == 0


def test_saved_pixels_are_what_diagnostics_see(tmp_path):
    stack = np.stack([np.full((8, 8, 3), v, np.float32) for v in (0.2, 0.5, 0.8)])
    image = fuse("mertens", stack)
    quantised = quantize(image)
    assert np.allclose(quantised * 255, np.rint(quantised * 255))
    assert np.abs(quantised - image).max() <= 0.5 / 255 + 1e-7


def test_only_finite_scores_count_and_expected_jobs_come_from_tasks(synthetic, tmp_path):
    run = tmp_path / "run"
    good = task(synthetic, methods=("mertens",))
    engine.standard_task(good, run)
    engine._append_scores(
        run,
        [
            {
                "id": "toy--mertens__own",
                "case": "toy--mertens",
                "metric": "mef_ssim",
                "target": "own",
                "score": "inf",
                "seconds": 1,
                "error": "",
                "runtime": "matlab",
            },
            {
                "id": "stray__own",
                "case": "stray",
                "metric": "mef_ssim",
                "target": "own",
                "score": "0.9",
                "seconds": 1,
                "error": "",
                "runtime": "matlab",
            },
        ],
    )
    summary = engine.summarise(run, [good])
    assert summary["jobs_expected"] == 1 and summary["jobs_valid"] == 0
    assert summary["jobs_failed"] == 1 and summary["unexpected_score_rows"] == 1


def test_resume_redoes_a_case_whose_output_changed(synthetic, tmp_path):
    run = tmp_path / "run"
    engine.standard_task(task(synthetic, methods=("mertens",)), run)
    (run / "fused" / "toy--mertens.png").write_bytes(b"tampered")
    assert engine._done_cases(run) == set()
    assert not (run / "cases" / "toy--mertens.json").exists()


def test_truncated_score_row_is_rescored_on_resume(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    (run / "scores.csv").write_text(
        "id,case,metric,target,score,seconds,error,runtime\n"
        "a__own,a,mef_ssim,own,0.9,1,,matlab\n"
        "b__own,b,mef_ssim,own,,2,matlab_error,matlab\n"
        "c__own,c\n",
        encoding="utf-8",
    )
    assert engine._scored(run) == {"a__own", "b__own"}  # c was cut off mid-write
    assert len(engine._score_rows(run)) == 2


def test_score_row_cut_at_any_field_is_rescored(tmp_path):
    full = "c__own,c,mef_ssim,own,0.8123,6.5,,matlab"
    header = "id,case,metric,target,score,seconds,error,runtime\n"
    run = tmp_path / "run"
    run.mkdir()
    # every proper prefix of the row, as an interrupted write would leave it
    for cut in range(1, len(full)):
        (run / "scores.csv").write_text(header + full[:cut] + "\n", encoding="utf-8")
        assert engine._scored(run) == set(), full[:cut]
    (run / "scores.csv").write_text(header + full + "\n", encoding="utf-8")
    assert engine._scored(run) == {"c__own"}


def test_score_row_for_another_metric_or_runtime_is_rescored(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    (run / "scores.csv").write_text(
        "id,case,metric,target,score,seconds,error,runtime\n"
        "a__own,a,mef_ssim,own,0.9,1,,matlab\n"
        "b__own,b,mef_ssimd,own,0.9,1,,matlab\n"
        "c__own,c,mef_ssim,own,0.9,1,,octave\n"
        "z__own,z,mef_ssim,own,0.9,1,,matlab\n",
        encoding="utf-8",
    )
    owed = {f"{x}__own": (x, "own", "mef_ssim") for x in "abc"}
    # b claims the wrong metric and c the wrong runtime; z is outside this job list
    assert engine._scored(run, owed) == {"a__own", "z__own"}
