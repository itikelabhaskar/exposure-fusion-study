# Evaluation

| Study | Evidence | Measurements |
|---|---|---|
| Implementation validation | [100-pair report](validation/REPORT.md) | [Per-pair agreement](validation/pairs.csv) |
| Static fusion | [MEFB report](static/REPORT.md) | [Per-scene MEF-SSIM](static/scores.csv) |
| Residual misalignment | [Raw, ECC and SIFT arms](misalignment/REPORT.md) | [Per-case scores](misalignment/case-scores.csv) |
| Moving objects | [DeghostingIQA report](dynamic/REPORT.md) | [Per-case scores](dynamic/case-scores.csv) |
| Exposure count and selection | [SICE report](exposure/REPORT.md) | [Per-case scores](exposure/case-scores.csv) |
| Ablation | [Pyramid depth and cue weights](ablation/REPORT.md) | [Per-case scores](ablation/case-scores.csv) |
| Runtime | [Hardware and timing protocol](runtime/REPORT.md) | [Timed repeats](runtime/repeats.csv) |
| Camera shake with object motion | [Registration study](shake/REPORT.md) | [Per-case scores](shake/case-scores.csv) |

Each report identifies the dataset, scoring conditions and sample size. The dynamic report records the unreadable published Wroclav image. [Visual findings](project/VISUAL_QA.md) and the [regeneration check](project/REGENERATION.md) accompany the numerical results.

## Memorial benchmark example

Memorial is one static MEFB scene with two exposures. Each method fuses the same native 341 × 512 RGB pair with its default settings and original alignment. The official MATLAB metric scored each saved RGB8 output against the two input exposures.

| Method | MEF-SSIM |
|---|---:|
| Mertens | 0.9526 |
| SPD-MEF baseline | 0.9575 |
| SPD-MEF robust | 0.7689 |

On this scene the baseline and Mertens have similar scores. Inspect the green cast in the shadows of the robust result to see where its lower score accompanies a visible change. The full static study includes 100 pairs. This example illustrates the comparison on one of them.

The [demo](../Code/run_memorial.py) recomputes all three images. For each result it checks the SHA-256 of the decoded RGB8 pixels, then prints the recorded MATLAB score. The [reference record](memorial.json) comes from run `static-ff0b6573-976e0283`.

[All 100 MEFB scene scores](static/scores.csv) are available for the static comparison.
