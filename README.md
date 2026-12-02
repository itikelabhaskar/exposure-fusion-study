# Multi-exposure image fusion under motion and misalignment

How well do two classical fusion methods preserve detail when exposures line up, the camera shifts, or an object moves between shots? We compare Mertens exposure fusion and SPD-MEF on MEFB, SICE and DeghostingIQA. The output is a display-ready image.

Repository: [github.com/itikelabhaskar/exposure-fusion-study](https://github.com/itikelabhaskar/exposure-fusion-study)

## Team

| Workstream | Lead |
|---|---|
| Mertens exposure fusion (2007), pyramid blending and reproduction checks | [Itikela Bhaskar](https://github.com/itikelabhaskar) |
| SPD-MEF (2017), patch decomposition and ghost removal | [Rachit Mehta](https://github.com/Rmehta-sudo) |
| Datasets, benchmark design, metrics and evaluation | [Sarthak Mishra](https://github.com/Sarthak-Mishra2105) |

## Report and presentation

- [Final report (PDF)](Project%20Report/report/report.pdf) and [LaTeX source](Project%20Report/report/report.tex)
- [25-minute presentation (PowerPoint)](Project%20Report/presentation/Multi-Exposure_Image_Fusion_Under_Object_Motion_and_Residual_Misalignment_3.pptx). Slide 37 (live demo, after the talk) opens the scene viewer on the presentation machine.
- [Submitted proposal (PDF)](Project%20Report/Proposal/Multi_Exposure_Image_fusion_revised_proposal.pdf) and [proposal source](Project%20Report/Proposal/dip_proposal.tex)
- [Evaluation reports, scores and timing measurements](Evaluation/README.md)
- [Exposure Atlas](Website/README.md), the offline presentation website for all 150 scenes
- [Reproduction guide](Project%20Report/REPRODUCE.md) and [study protocol](PROTOCOL.md)

## Run a real exposure pair

From the repository root, run:

```sh
uv run --script Code/run_memorial.py
```

The [Python example](Code/run_memorial.py) fetches two original exposures of Memorial from the pinned MEFB repository, verifies their hashes and fuses them at 341 × 512 pixels. Open the three PNGs in `Outputs/Memorial/` to compare the shadows inside the building. If you already have MEFB, append `--mefb-root /path/to/MEFB` to use your local images.

## Code and data

| Directory | Contents |
|---|---|
| [Code/mef](Code/mef/) | Python fusion methods, dataset loaders, registration, metric interface and experiment runner |
| [Code/tests](Code/tests/) | Tests for the pipeline, metrics and reporting |
| [configs](configs/) and [manifests](Evaluation/manifests/) | Study parameters, scene selection, exposure order and input checksums |
| [matlab](matlab/) | MATLAB reference runs and quality-metric drivers |
| [scripts](scripts/) | Fetch data, run studies, build the research dashboard and the presentation viewer |
| [Project Report/analysis](Project%20Report/analysis/) | Camera shake, motion, failure cases and parameter sensitivity |

Run `uv sync --locked` and `uv run pytest -q` for the full test suite. The reproduction guide covers dataset downloads, full study runs and the two offline viewers.
