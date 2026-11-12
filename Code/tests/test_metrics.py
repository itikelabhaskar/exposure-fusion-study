"""Metrics stage: diagnostics, reference-only PSNR/SSIM, bridge plumbing, Octave shims.

Tests marked `runtime` need Octave (or MATLAB via MEF_RUNTIME) and the fetched metric
code; they skip cleanly when either is missing. Everything else is synthetic.
"""

import numpy as np
import pytest
from scipy.signal import convolve2d

from mef.data.io import write_image
from mef.metrics import bridge
from mef.metrics.diagnostics import clipping, diagnose, laplacian_variance, local_contrast
from mef.metrics.reference import Reference, psnr, ssim

REPO = bridge.REPO


def runtime_or_skip(*needed: str) -> bridge.Runtime:
    try:
        runtime = bridge.find_runtime()
    except FileNotFoundError:
        pytest.skip("no Octave/MATLAB runtime")
    for path in needed:
        if not (REPO / path).exists():
            pytest.skip(f"{path} not fetched")
    return runtime


# ----------------------------------------------------------------- diagnostics


def test_diagnostics_on_known_images():
    flat = np.full((32, 32, 3), 0.5)
    assert laplacian_variance(flat) == pytest.approx(0.0, abs=1e-12)
    assert local_contrast(flat) == pytest.approx(0.0, abs=1e-7)
    assert clipping(flat) == (0.0, 0.0)
    checker = np.indices((32, 32)).sum(0) % 2
    checker = np.repeat(checker[..., None], 3, axis=2).astype(np.float64)
    assert laplacian_variance(checker) > 1.0 and local_contrast(checker) > 0.4
    half = np.zeros((10, 10, 3))
    half[5:] = 1.0
    assert clipping(half) == (50.0, 50.0)


def test_diagnose_with_crops():
    image = np.zeros((20, 20, 3))
    image[:10, :10] = 1.0
    out = diagnose(image, {"highlights": {"y": 0, "x": 0, "size": 10}})
    assert out["near_white_pct@highlights"] == 100.0 and out["near_white_pct"] == 25.0


# ------------------------------------------------------------ reference metrics


def test_reference_metrics_require_a_named_reference():
    rng = np.random.default_rng(0)
    image = rng.random((32, 32, 3))
    with pytest.raises(TypeError):
        psnr(image, image)  # a bare array is refused
    with pytest.raises(ValueError):
        Reference(image, " ")
    ref = Reference(image, "synthetic")
    assert ssim(image, ref) == pytest.approx(1.0)
    assert psnr(np.clip(image + 0.01, 0, 1), ref) > 35
    with pytest.raises(ValueError):
        psnr(image[:16], ref)


# ------------------------------------------------------------ bridge plumbing


def test_job_file_rejects_separators(tmp_path):
    bridge._write_jobs(tmp_path / "ok.csv", [bridge.Job("a", tmp_path / "f.png", (tmp_path,))])
    with pytest.raises(ValueError):
        bridge._write_jobs(tmp_path / "bad.csv", [bridge.Job("a,b", tmp_path, (tmp_path,))])


def test_score_rejects_duplicates_and_unknown_metric(tmp_path):
    job = bridge.Job("a", tmp_path, (tmp_path,))
    with pytest.raises(ValueError):
        bridge.score([job, job], "mef_ssim", runtime=bridge.Runtime("octave", "x"))
    with pytest.raises(ValueError):
        bridge.score([job], "psnr", runtime=bridge.Runtime("octave", "x"))


# ------------------------------------------- MATLAB disk footprint (Octave shim)


def matlab_disk_nhood(r: int) -> np.ndarray:
    """Python twin of matlab/octave_compat/matlab_disk_nhood.m (strel.m, n = 4)."""
    if r < 3:
        yy, xx = np.mgrid[-r : r + 1, -r : r + 1]
        return xx**2 + yy**2 <= r**2
    theta = np.pi / 8
    k = 2 * r / (1 / np.tan(theta) + 1 / np.sin(theta))
    nhood = np.ones((1, 1), bool)
    for v in ([1, 0], [1, 1], [0, 1], [-1, 1]):
        p = int(np.floor(k / np.hypot(*v)))
        offsets = np.outer(np.arange(-p, p + 1), v)
        ext = np.abs(offsets).max(0)
        line = np.zeros(2 * ext + 1, bool)
        line[offsets[:, 0] + ext[0], offsets[:, 1] + ext[1]] = True
        nhood = convolve2d(nhood.astype(float), line.astype(float)) > 0
    rows = np.nonzero(nhood)[0] - (nhood.shape[0] + 1) // 2 + 1
    length = 2 * ((r - rows.max()) - 1) + 1
    if length >= 3:
        nhood = convolve2d(nhood.astype(float), np.ones((1, length))) > 0
        nhood = convolve2d(nhood.astype(float), np.ones((length, 1))) > 0
    return nhood


def test_disk_footprint_matches_native_matlab_facts():
    # Evaluation/m3/NOTES.md, from native MATLAB getnhood(strel('disk', 21)): 41x41, top row 21.
    n21 = matlab_disk_nhood(21)
    assert n21.shape == (41, 41) and n21[0].sum() == 21
    for r in (5, 11, 21, 31):
        n = matlab_disk_nhood(r)
        assert np.array_equal(n, n[::-1]) and np.array_equal(n, n.T)


@pytest.mark.parametrize("r", [3, 11, 21])
def test_octave_disk_footprint_matches_python(r, tmp_path):
    runtime = runtime_or_skip()
    out = tmp_path / "n.txt"
    statement = (
        f"addpath('{bridge._quote(REPO / 'matlab' / 'octave_compat')}'); "
        f"dlmwrite('{bridge._quote(out)}', double(matlab_disk_nhood({r})));"
    )
    import subprocess

    subprocess.run(runtime.command(statement), check=True, capture_output=True, timeout=600)
    assert np.array_equal(np.loadtxt(out, delimiter=",").astype(bool), matlab_disk_nhood(r))


# ------------------------------------------------- official metric sanity checks


def synthetic_stack(rng, k=3, shape=(48, 64)):
    base = rng.random(shape)
    return [np.repeat(np.clip(base * g, 0, 1)[..., None], 3, 2) for g in np.linspace(0.4, 1.6, k)]


def test_mef_ssim_sanity_through_bridge(tmp_path):
    runtime = runtime_or_skip("external/MEFB/metrics/mef_ms_ssim.m")
    rng = np.random.default_rng(1)
    stack = synthetic_stack(rng)
    paths = []
    for i, im in enumerate(stack):
        write_image(tmp_path / f"in{i}.png", im)
        paths.append(tmp_path / f"in{i}.png")
    write_image(tmp_path / "noise.png", rng.random(stack[0].shape))
    jobs = [
        bridge.Job("identical", paths[1], tuple([paths[1]] * 3)),  # one image, repeated
        bridge.Job("middle", paths[1], tuple(paths)),
        bridge.Job("noise", tmp_path / "noise.png", tuple(paths)),
    ]
    result = bridge.score(jobs, "mef_ssim", workers=2, runtime=runtime).set_index("id")
    assert (result["error"] == "").all(), result["error"].tolist()
    assert result.loc["identical", "score"] == pytest.approx(1.0, abs=1e-6)
    assert result.loc["middle", "score"] > result.loc["noise", "score"]
