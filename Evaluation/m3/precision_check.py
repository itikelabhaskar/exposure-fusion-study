"""Labelled native single-input intervention; never changes package defaults."""

import os
import subprocess
from pathlib import Path

from common import OUT, ROOT, save_json, sha256
from scipy.io import loadmat


def main():
    script = OUT / "precision_probe.m"
    escaped = ROOT.as_posix().replace("'", "''")
    script.write_text(
        f"root='{escaped}';\n"
        "a=fullfile(root,'external','spd-mef','SPD-MEF'); addpath(a);"
        "addpath(fullfile(a,'support functions'));"
        "addpath(fullfile(root,'external','m3_instrumented'));\n"
        "s=load(fullfile(root,'results','m3','reference_matlab','reference.mat'),'I');\n"
        "I=double(single(s.I)); robust=spd_mef(I);\n"
        "baseline=m3_instrumented(I,'m3Baseline',true); runtime_version=version;\n"
        "save(fullfile(root,'results','m3','precision_probe.mat'),'I','robust',"
        "'baseline','runtime_version','-v7'); fprintf('precision_probe=PASS\\n');\n",
        encoding="utf-8",
    )
    executable = Path(os.environ["ProgramFiles"]) / "MATLAB/R2026b/bin/matlab.exe"
    with (OUT / "precision_probe.log").open("w") as stream:
        result = subprocess.run(
            [str(executable), "-batch", "run('" + script.as_posix() + "')"],
            cwd=ROOT,
            stdout=stream,
            stderr=subprocess.STDOUT,
        )
    if result.returncode:
        raise RuntimeError("native precision intervention failed; see ignored log")
    native = loadmat(OUT / "precision_probe.mat", simplify_cells=True)
    import numpy as np
    from common import stats

    from mef.fusion.spd_mef import fuse

    stack = native["I"].transpose(3, 0, 1, 2).astype(np.float32)
    rows = {v: stats(fuse(stack, variant=v), native[v]) for v in ["baseline", "robust"]}
    save_json(
        OUT / "precision_check.json",
        {
            "rows": rows,
            "runtime_version": native["runtime_version"],
            "script_sha256": sha256(script),
            "mat_sha256": sha256(OUT / "precision_probe.mat"),
            "intervention": "native double(single(I)); Python defaults unchanged",
        },
    )
    print("precision_check=PASS")


if __name__ == "__main__":
    main()
