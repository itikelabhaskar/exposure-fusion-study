# Additional experiments

## How to run it

Prerequisites as in `Project Report/REPRODUCE.md` (data, external code, MATLAB R2026b with the
Image Processing Toolbox; `MEF_MATLAB` if MATLAB is not on the default path).

```
uv run python scripts/explore.py run explorer --workers 2      # authors' MATLAB code, all 150 scenes, with maps
uv run python scripts/explore.py run sweep-quick --workers 3   # 1,390 MATLAB jobs (about 1.5 h)
uv run python scripts/explore.py run sweep-full --workers 3    # 1,650 MATLAB jobs (about 1.5 h)
uv run python scripts/explore.py run sweep-two --workers 3     # 400 jobs: two-photo brackets outside MEFB (20 min)
uv run python scripts/explore.py summarise sweep-quick         # and sweep-full, sweep-two
uv run python scripts/analyze_extensions.py                    # failure / motion / metric numbers + figures
uv run python scripts/crosscheck_team.py                       # team runs vs authors' MATLAB code
uv run python scripts/adaptive.py sweep-full                   # held-out per-scene rules
uv run python -m mef.experiments configs/shake.toml --metric-workers 8   # camera shake: 600 MATLAB jobs (about 35 min)
uv run python scripts/analyze_shake.py                         # -> Evaluation/shake/REPORT.md
uv run python scripts/build_dashboard.py                       # results/dashboard/index.html
uv run python scripts/serve_dashboard.py                       # http://localhost:8010/dashboard/ (never stale)
uv run python scripts/deck_assets.py && node Project Report/presentation/build_deck.js   # the talk (npm install pptxgenjs once)
```

Runs resume: a job whose `result.json` already holds every requested score is skipped.
MATLAB occasionally fails a job with licence-service error 5006 when several workers
start at once; rerunning the same command retries only those jobs.

## Notes (each is a dashboard page)

| Note | One line |
|---|---|
| proposal_audit.md | every promise of the proposal: done / partial / changed, with evidence; contradictions C1–C16 |
| code_audit_fusion.md, code_audit_pipeline.md | line-by-line checks of both methods and the evaluation; no bug changes a reported number |
| crosscheck.md | team images and means reproduced with the authors' MATLAB code on a second machine; NoiseCam explained |
| benchmark.md | what each dataset and metric tests and cannot see |
| failures.md | why robust SPD-MEF loses on static pairs, Mertens' failure modes, SICE, diagnostics |
| motion.md | robust SPD-MEF is ghost-free on 20/20 scenes but shows the reference's version of moving content |
| metric_trust.md | agreement with people, the static metric rewarding ghosts, colour blindness (tested) |
| sweeps.md, adaptive.md | sensitivity of every setting; can a cheap rule pick settings per scene? |
| shake.md | camera shake with moving objects: register (SIFT, not ECC), then robust SPD-MEF; ~0.01 short of a still camera |
| related_work.md, paper_numbers.md | later work, camera-motion work, published numbers next to ours |
| demo.md | the live demo (`matlab/live_demo.m`) |

The dashboard also has a Guide page (`scripts/dashboard/guide.html`: the project, every page
and every number explained) and a Documents group showing the talk, proposal and report PDFs.
