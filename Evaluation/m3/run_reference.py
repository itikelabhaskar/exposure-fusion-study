import argparse
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument("runtime", choices=["matlab", "octave"])
a = parser.parse_args()
if a.runtime == "matlab":
    exe = Path(os.environ["ProgramFiles"]) / "MATLAB/R2026b/bin/matlab.exe"
    command = [str(exe), "-batch", "addpath('matlab'); m3_reference"]
else:
    exe = Path(os.environ["ProgramFiles"]) / "GNU Octave/Octave-11.3.0/mingw64/bin/octave-cli.exe"
    command = [str(exe), "--no-gui", "--quiet", "--eval", "addpath('matlab'); m3_reference"]
out = root / "results/m3" / f"reference_{a.runtime}"
out.mkdir(parents=True, exist_ok=True)
begin = time.perf_counter()
with (out / "driver.log").open("w") as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
record = {
    "runtime": a.runtime,
    "exit_code": run.returncode,
    "wall_seconds": time.perf_counter() - begin,
    "driver_sha256": hashlib.sha256((root / "matlab/m3_reference.m").read_bytes()).hexdigest(),
}
(out / "execution.json").write_text(json.dumps(record, indent=2))
if run.returncode:
    raise SystemExit(run.returncode)
print("native_export=PASS")
