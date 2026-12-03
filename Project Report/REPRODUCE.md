# Reproducing every result

This guide sets the project up on a new machine and regenerates every number, table and
figure in the report (Committed Outcome 1). One command does the work; the steps before
it install the tools and fetch what cannot be committed.

## 1. Prerequisites

| Need | Version used | Why |
|---|---|---|
| Windows 10/11, macOS or Linux | Windows 11 | paths are relative; the full regeneration was run on Windows |
| [uv](https://docs.astral.sh/uv/) | 0.9+ | installs Python 3.12 and the exact dependency pins in `uv.lock` |
| MATLAB + Image Processing Toolbox | R2026b, IPT 26.2 | every reported quality score runs the official MATLAB metric code |
| 7-Zip | 24+ | extracts the dataset archives (`.rar`, `.zip`) |
| git | 2.40+ | the fetcher clones the pinned reference code |
| MiKTeX, MacTeX or TeX Live (`pdflatex`, with `beamer`) | any recent | builds the report and slides |
| Disk | about 40 GB free | downloads 10 GB, extracted data 20 GB, results a few GB |

Installing the tools (MATLAB comes from MathWorks with your licence; add the Image
Processing Toolbox in its installer):

| System | Command |
|---|---|
| Windows | `winget install astral-sh.uv 7zip.7zip Git.Git MiKTeX.MiKTeX` |
| macOS | `brew install uv sevenzip git` and MacTeX from tug.org/mactex |
| Linux (Debian/Ubuntu) | `curl -LsSf https://astral.sh/uv/install.sh \| sh`, then `sudo apt install p7zip-full git texlive-latex-extra` |

Check them: `uv --version`, `git --version`, `7z` (or `7zz` on macOS), `pdflatex --version`,
and `matlab -batch "disp(ver('images'))"`, which must list the Image Processing Toolbox.

MATLAB is found on `PATH` or in the standard install folders (`C:\Program Files\MATLAB\R*`,
`/Applications/MATLAB_R*.app`, `/usr/local/MATLAB/R*`, `/opt/MATLAB/R*`); otherwise set
`MEF_MATLAB` to its executable. Another MATLAB release should give the same scores to
within rounding, but the bit-identical comparison of section 4 was made with R2026b. GNU
Octave can run the static metric for development but is never used for reported numbers
(`PROTOCOL.md`, section 1).

## 2. Install, test, fetch code and data (about 10 GB download)

```sh
uv sync                                   # Python 3.12 and the pinned packages
uv run pytest -q                          # synthetic tests, no data or MATLAB needed
uv run python scripts/fetch_external.py   # pinned code and datasets
uv run python scripts/verify_data.py      # every dataset file against its sha256
```

`fetch_external.py` clones the authors' Mertens code, MEFB's toolkit and inputs, and the
MEF-SSIMd code at pinned commits into `external/`, downloads SPD-MEF's code archive, and
downloads the MEFB fused images, DeghostingIQA and both SICE parts into `data/`. Every
archive is checked against its pinned SHA-256 before extraction, and a dropped download
resumes when rerun. Nothing it fetches is committed. `verify_data.py` must end with:

```
mefb: 2300/2300 files verified
deghostingiqa: 264/264 files verified
sice_subset: 288/288 files verified
```

If Google Drive refuses a download (a quota or "too many users" page), download the file
in a browser and save it under `data/archives/` with the name below, then rerun the
fetcher: it checks the hash and extracts.

| Resource | Browser link | Save as `data/archives/...` | Size |
|---|---|---|---|
| MEFB fused images | drive.google.com/file/d/1qB3UwFDWWe1Uq5L7aJPj2Hzkdat94Mu0 | `mefb_fused_images.zip` | 0.4 GB |
| DeghostingIQA | drive.google.com/file/d/1GlOoGBVdkfCEVDt7o-RY2gH_zs9WHoo8 | `DeghostingIQADatabase.rar` | 0.25 GB |
| SICE part 1 | drive.google.com/file/d/1HiLtYiyT9R7dR9DRTLRlUUrAicC4zzWN | `SICE_Dataset_Part1.rar` | 4.2 GB |
| SICE part 2 | drive.google.com/file/d/16VoHNPAZ5Js19zspjFOsKiGRrfkDgHoN | `SICE_Dataset_Part2.rar` | 5.3 GB |

Tested on 2026-11-12 from a clean clone of GitHub on a new folder: `uv sync` 4.5 min, the
fetch and extraction 35 min (the 457 MB MEFB repository clones slowly; Drive gave about
8 MB/s), `verify_data.py` all files verified, and the quick check of section 3 3 min with
the committed definitions rebuilt unchanged.

## 3. Regenerate everything

First a quick check that MATLAB and the data work together (a few minutes): it decodes the
study inputs with MATLAB and rebuilds the committed definitions, and stops if anything
comes out different.

```sh
uv run python scripts/reproduce_all.py --only verify inputs crops selections camera
```

Then the whole run (about 5.5 hours on a 32-thread laptop; longer with fewer cores):

```sh
uv run python scripts/reproduce_all.py --plan          # list the steps
uv run python scripts/reproduce_all.py                 # run them all
uv run python scripts/reproduce_all.py --workers 3     # the same, with fewer parallel
                                                       # MATLAB workers (less memory)
uv run python scripts/reproduce_all.py --from dynamic  # continue from a step
```

The raw runs (`results/`, about 9 GB) are not in git; the committed reports, figures and
PDFs are. On a fresh clone, `check_provenance.py` and the dashboard therefore report the
cited runs as missing until you regenerate them (or copy a teammate's `results/`). A full
regeneration rewrites the study reports, `numbers.json` and the PDFs so they cite your own
runs; only the run names, commits and timings change. Do not commit those rewrites unless
you mean to replace the record.

| Step | What it does | Time (fresh clone, 32-thread laptop) |
|---|---|---|
| verify | sha256 of every manifest file (2,852) | 1 s |
| inputs | MATLAB decodes and resizes the study inputs; must equal the committed manifests | 2 min |
| crops, selections, camera | input-only definitions; must equal the committed files | 1 min |
| validation | authors' code and ours on all 100 MEFB pairs (CO2) | 4 min, plus the authors' MATLAB code once* |
| static | 300 cases, MEF-SSIM (CO3) | 18 min |
| misalignment | 5,220 cases, MEF-SSIM (CO5) | 2 h 8 min |
| dynamic | 240 cases, MEF-SSIMd (CO6) | 34 min |
| exposure | 540 cases, 990 MEF-SSIM jobs (CO4) | 1 h 26 min |
| ablation | 1,219 cases (CO7) | 59 min |
| runtime | warm repeated timing on an idle machine (CO7) | 12 min |
| analysis | statistics, tables, figures, `Evaluation/analysis/numbers.json` | 4 min |
| report | builds `Project Report/report/report.pdf` and `Project Report/slides/slides.pdf` | 8 s |
| dashboard | `results/dashboard/index.html` | 1 s |

Times are measurements from the documented regeneration on the study laptop.

Every step resumes: rerunning skips finished cases and scored jobs. A study refuses to run
from a tree with uncommitted changes to code, configs, manifests or MATLAB glue, so every
result is tied to a commit. `uv run python -m mef.experiments <config> --limit 2` runs a
labelled two-scene audit of any study.

## 4. Check the results

```sh
uv run pytest -q                              # synthetic tests, no datasets needed
uv run python scripts/check_provenance.py     # every report traces to a clean, complete run
```

Results land in `results/<study>/<name>-<config hash>-<commit>/`: one JSON record per
fused case, the RGB8 image the metric scored, `scores.csv`, `provenance.json` and
`summary.json` (expected / attempted / valid / failed counts).

The dashboard, `results/dashboard/index.html`, is the quickest overview: open it in any
browser (it works offline). It shows each Committed Outcome with its evidence, every study
report with its figures and image galleries, every run with its completeness, and the
visual-QA contact sheets. It is rebuilt by the last step of `reproduce_all.py`, or alone
with `uv run python scripts/build_dashboard.py`; being under `results/`, it is not in git.
Serve it with

```sh
uv run python scripts/serve_dashboard.py      # then open http://localhost:8010/dashboard/
```

rather than `python -m http.server`: it tells the browser to re-check every page, so after a
rebuild every page shows the new version on the next click (no per-page reloads). Its Guide
page explains every page and number.

### Presentation viewer

The professor-facing viewer opens at `results/atlas/index.html`. It packages
the full-size scored MATLAB explorer PNGs, the input files for those runs, fixed
crop coordinates, and selected camera-shake and talk examples. TIFF inputs are
repacked losslessly as browser-readable PNG. The SICE and DeghostingIQA images
use the study dimensions in PLAN D4. Only the library thumbnails are resized.

Prepare the datasets and study inputs first. To regenerate the scene images and the separate camera-shake arm, run:

```sh
uv run python scripts/explore.py run explorer --workers 3
uv run python -m mef.experiments configs/shake.toml
uv run python scripts/analyze_shake.py
```

The prepared talk crops and quality maps are in `Project Report/presentation/assets/`.
The builder also reads the runs cited by the exposure-count and ablation reports
(`configs/exposure.toml` for the SICE **Exposure count** view, `configs/ablation.toml`
for **Mertens ablations**).

Run `uv run python scripts/build_atlas.py`, then open `results/atlas/index.html`
directly. On another presentation machine, copy the entire generated atlas folder.
For a localhost session rooted at the viewer alone, run
`uv run python -m http.server 8020 --bind 127.0.0.1 --directory results/atlas`
and open `http://127.0.0.1:8020/`.

To compare a fresh regeneration with the committed results, from the original checkout:

```sh
uv run python scripts/compare_regeneration.py <fresh clone root>
```

It writes `Evaluation/project/REGENERATION.md`: per study, the cases with bit-identical fused
images and the equal scores, the validation agreement values, and every report number
except run paths, commits and timings.

## 5. Where each reported result comes from

| Outcome | Config or script | Report |
|---|---|---|
| CO2 validation | `Evaluation/validation/validate.py` | `Evaluation/validation/REPORT.md` |
| CO3 static | `configs/static.toml` | `Evaluation/static/REPORT.md` |
| CO4 exposure | `configs/exposure.toml` | `Evaluation/exposure/REPORT.md` |
| CO5 misalignment | `configs/misalignment.toml` | `Evaluation/misalignment/REPORT.md` |
| CO6 dynamic | `configs/dynamic.toml` | `Evaluation/dynamic/REPORT.md` |
| CO7 ablations, runtime | `configs/ablation.toml`, `Evaluation/runtime/benchmark.py` | `Evaluation/ablation/REPORT.md`, `Evaluation/runtime/REPORT.md` |
| CO8 report, slides | `Project Report/build.py` | `Project Report/report/`, `Project Report/slides/` |

Method conventions (where the papers are silent and the authors' code decides) are in
`Evaluation/m2/NOTES.md` and `Evaluation/m3/NOTES.md`; every study decision is in `PROTOCOL.md`
section 1.
