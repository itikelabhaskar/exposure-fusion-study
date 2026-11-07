"""Bridge to the official MATLAB metric code (MEF-SSIM, MEF-SSIMd), never reimplemented.

Python writes a job list (fused image path + input paths), N interpreter processes each
score a share of it with matlab/mef_metrics_batch.m, and the CSVs are parsed back. Files
go in and out, so the official code sees exactly what MATLAB's imread gives it: score
8-bit lossless files (PNG/TIFF) written by mef.data.io.write_image.

Runtime selection: $MEF_RUNTIME = "octave" (default) or "matlab". Executables come from
$MEF_OCTAVE / $MEF_MATLAB, else PATH, else the default Windows install locations.
Under Octave, MEF-SSIMd uses an approximate imhistmatch, so its scores are labelled
`approximate=True` and are not comparable with published MEF-SSIMd numbers (PROTOCOL.md).
"""

import csv
import glob
import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[3]
METRICS = ("mef_ssim", "mef_ssimd")


@dataclass(frozen=True)
class Job:
    id: str
    fused: Path
    inputs: tuple[Path, ...]
    resize: tuple[int, int] | None = None  # (H, W): imresize the inputs inside MATLAB/Octave


@dataclass(frozen=True)
class Runtime:
    name: str  # "octave" | "matlab"
    executable: str

    def command(self, statement: str) -> list[str]:
        if self.name == "octave":
            return [
                self.executable,
                "--no-gui",
                "--quiet",
                "--no-window-system",
                "--eval",
                statement,
            ]
        # One computational thread per worker: parallelism comes from worker count.
        return [self.executable, "-singleCompThread", "-batch", statement]

    def version(self) -> str:
        out = subprocess.run(
            self.command("disp(version)"), capture_output=True, text=True, timeout=600
        )
        return out.stdout.strip().splitlines()[-1] if out.stdout.strip() else "unknown"


def find_runtime(name: str | None = None) -> Runtime:
    name = (name or os.environ.get("MEF_RUNTIME", "octave")).lower()
    if name == "octave":
        candidates = [os.environ.get("MEF_OCTAVE"), shutil.which("octave-cli")]
        candidates += sorted(
            glob.glob(r"C:\Program Files\GNU Octave\Octave-*\mingw64\bin\octave-cli.exe"),
            reverse=True,
        )
        candidates += sorted(
            glob.glob(
                os.path.expandvars(
                    r"%LOCALAPPDATA%\Programs\GNU Octave\Octave-*\mingw64\bin\octave-cli.exe"
                )
            ),
            reverse=True,
        )
    elif name == "matlab":
        candidates = [os.environ.get("MEF_MATLAB"), shutil.which("matlab")]
        for pattern in (  # newest release first, on Windows, macOS and Linux
            r"C:\Program Files\MATLAB\R*\bin\matlab.exe",
            "/Applications/MATLAB_R*.app/bin/matlab",
            "/usr/local/MATLAB/R*/bin/matlab",
            "/opt/MATLAB/R*/bin/matlab",
        ):
            candidates += sorted(glob.glob(pattern), reverse=True)
    else:
        raise ValueError(f"unknown runtime {name!r}")
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return Runtime(name, str(candidate))
    raise FileNotFoundError(f"no {name} executable found; set MEF_{name.upper()}")


def _quote(path: Path) -> str:
    return str(Path(path).resolve()).replace("\\", "/").replace("'", "''")


def _write_jobs(path: Path, jobs: list[Job]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        handle.write("id,fused,inputs,resize\n")
        for job in jobs:
            fields = [job.id, _quote(job.fused), "|".join(_quote(p) for p in job.inputs)]
            if any(c in f for f in fields for c in ",\n") or "|" in job.id:
                raise ValueError(f"job {job.id}: ids and paths must not contain , | or newlines")
            fields.append("" if job.resize is None else f"{job.resize[0]} {job.resize[1]}")
            handle.write(",".join(fields) + "\n")


POLL_S = 1.0


def _kill(proc: subprocess.Popen) -> None:
    """Stop a worker and every child it started (MATLAB's launcher spawns one)."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    else:
        proc.kill()
    proc.wait()


EXIT_GRACE_S = 30.0  # seconds a finished worker may take to exit


def score(
    jobs: list[Job],
    metric: str,
    workers: int | None = None,
    runtime: Runtime | None = None,
    timeout: float | None = None,
    log_dir: Path | None = None,
) -> pd.DataFrame:
    """Score every job; returns one row per job: id, score, seconds, error, runtime info.

    Jobs are dealt round-robin to `workers` processes (default: CPU count - 1). A job that
    fails inside MATLAB/Octave gets score NaN and its error message; a worker that dies
    raises, so a partial result is never mistaken for a complete one. Completion is
    proven by the worker's `.done` marker, written after its CSV is closed, not by its
    exit code: a worker that hangs on exit after writing it is killed and accepted.
    """
    if metric not in METRICS:
        raise ValueError(f"metric must be one of {METRICS}")
    ids = [j.id for j in jobs]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate job ids")
    if not jobs:
        return pd.DataFrame(columns=["id", "score", "seconds", "error"])
    runtime = runtime or find_runtime()
    workers = max(1, min(workers or (os.cpu_count() or 2) - 1, len(jobs)))
    with tempfile.TemporaryDirectory(prefix="mef_metrics_", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        procs = []
        start = time.monotonic()
        finished: dict[int, float] = {}  # worker -> when its .done marker was first seen
        try:
            for w in range(workers):
                share = jobs[w::workers]
                jobs_csv, out_csv = tmp / f"jobs{w}.csv", tmp / f"out{w}.csv"
                _write_jobs(jobs_csv, share)
                statement = (
                    f"addpath('{_quote(REPO / 'matlab')}'); "
                    f"mef_metrics_batch('{_quote(jobs_csv)}', '{_quote(out_csv)}', '{metric}');"
                )
                log = (tmp / f"log{w}.txt").open("w", encoding="utf-8")
                procs.append(
                    (
                        subprocess.Popen(runtime.command(statement), stdout=log, stderr=log),
                        log,
                        out_csv,
                        w,
                    )
                )
            while True:
                running = 0
                for proc, _, out_csv, w in procs:
                    if proc.poll() is not None:
                        continue
                    if Path(f"{out_csv}.done").exists():
                        # MATLAB on Windows occasionally hangs on exit after its work is
                        # written; the marker proves the CSV is complete, so stop it.
                        seen = finished.setdefault(w, time.monotonic())
                        if time.monotonic() - seen > EXIT_GRACE_S:
                            _kill(proc)
                            continue
                    running += 1
                if not running:
                    break
                if timeout is not None and time.monotonic() - start > timeout:
                    raise subprocess.TimeoutExpired(runtime.name, timeout)
                time.sleep(POLL_S)
        finally:
            for proc, log, _, _ in procs:
                if proc.poll() is None:
                    _kill(proc)
                log.close()
            if log_dir is not None:
                Path(log_dir).mkdir(parents=True, exist_ok=True)
                for _, _, _, w in procs:
                    shutil.copyfile(tmp / f"log{w}.txt", Path(log_dir) / f"{metric}_worker{w}.log")
        for proc, _, out_csv, w in procs:
            if not Path(f"{out_csv}.done").exists():
                text = (tmp / f"log{w}.txt").read_text(encoding="utf-8", errors="replace")
                raise RuntimeError(
                    f"{runtime.name} worker {w} failed (exit {proc.returncode}):\n{text[-3000:]}"
                )
        frames = []
        for _, _, out_csv, _ in procs:
            with out_csv.open(encoding="utf-8") as handle:
                frames.append(pd.DataFrame(list(csv.DictReader(handle))))
    result = pd.concat(frames, ignore_index=True)
    missing = set(ids) - set(result["id"])
    if missing:
        raise RuntimeError(f"{len(missing)} jobs produced no output row: {sorted(missing)[:5]}")
    result["score"] = pd.to_numeric(result["score"], errors="coerce")
    result["seconds"] = pd.to_numeric(result["seconds"])
    result["error"] = result["error"].fillna("")
    result["metric"] = metric
    result["runtime"] = runtime.name
    result["approximate"] = metric == "mef_ssimd" and runtime.name == "octave"
    return result.set_index("id").loc[ids].reset_index()
