# Moving objects: does robust SPD-MEF really remove ghosts?

Extension analysis on the 20 DeghostingIQA scenes (3–10 hand-held exposures with people,
cars, animals and leaves moving). Images and scores from the authors' MATLAB code
(`scripts/explore.py`), MEF-SSIMd and MEF-SSIM from their official MATLAB code; numbers in
`results/explore/analysis.json`. Every scene can be opened in the explorer (DeghostingIQA
tab) with its rejection masks and synthetic replacements.

## Short answer

Yes, in every scene: robust SPD-MEF ranks first by MEF-SSIMd on **20 of 20** scenes,
mean 0.963 against 0.829 for Mertens and 0.848 for the SPD baseline (team run 0.9632;
authors' code here 0.9626, see Re-check of the numbers for the one scene that differs).
Looking at the images agrees: Mertens and the baseline show translucent copies of anything
that moved (the horse's head in `Horse`, people in `Arch`, `Readingman`, `ProfJeonEigth`,
the thrown toy in `Puppets`), robust SPD-MEF shows each object once.

Against the database's own nine deghosting methods (their published images, scored the same
way), robust SPD-MEF is first on **10 of 20** scenes and second on 8; median rank 1.5.
Counted from the cited dynamic run's `scores.csv` (MEF-SSIMd, unreadable images left out);
the median rank is also in `Evaluation/dynamic/REPORT.md`.

The baseline is no better than Mertens here: patches by themselves do not remove ghosts.
What does is the consistency test against one reference exposure.

## What robust SPD-MEF actually shows: the reference's version of the scene

Robust SPD-MEF does not reconstruct a moving object; it keeps the reference exposure's
version of every inconsistent region (rejected patches come from the reference re-toned).
Consequences, all visible in the explorer:

| Scene | What happens |
|---|---|
| [Office](explorer.html#/deghostingiqa/Office), [Forest](explorer.html#/deghostingiqa/Forest) | the walking person is **absent** from the reference exposure, so robust removes them entirely: no ghost, but no person either |
| [Puppets](explorer.html#/deghostingiqa/Puppets) | the thrown toy exists only in non-reference exposures and disappears |
| [NoiseCam](explorer.html#/deghostingiqa/NoiseCam) | 10 dim exposures; robust inherits the reference frame's noise, and its result depends on which near-identical frame is picked (the authors' code and our port pick different ones; MEF-SSIMd 0.865 vs 0.876) |
| [Horse](explorer.html#/deghostingiqa/Horse), [Arch](explorer.html#/deghostingiqa/Arch), [Readingman](explorer.html#/deghostingiqa/Readingman) | the moving subject is shown once, sharp, as in the reference |

So the method is ghost-free by construction, and the reference choice decides what the
moving content looks like. The reference is the middle exposure in all 12 three-exposure
scenes (the rule for three) and the least-clipped exposure in the other 8 (exposure 4 of 5
in three scenes, exposure 3 in three scenes with 4, 6 and 7 exposures, exposure 2 of 6 in
Campus, exposure 8 of 10 in NoiseCam).

![MEF-SSIMd gain of robust SPD-MEF over Mertens against the share of patches replaced](figures/dynamic_gain.png)

## How much is replaced, and does it relate to the gain?

- Robust replaces on average 28% of the non-reference patches (range 0.4% in
  `Llandudno` to 52% in `NoiseCam`).
- Its MEF-SSIMd gain over Mertens is slightly *smaller* where it replaces more
  (Spearman ρ = −0.44, p = 0.055, borderline): the scenes with the most replacement are
  dim or noisy (`NoiseCam`, `Readingman`, `Forest`), where the re-toned reference is
  noisier than the exposures it replaces.

## The static metric cannot see any of this

On the same 20 scenes MEF-SSIM ranks robust SPD-MEF **last in 19 of 20** (mean 0.928
against 0.962 for Mertens and 0.974 for the baseline) while MEF-SSIMd ranks it first in
20 of 20. MEF-SSIM rewards blending inconsistent structures, so ghosting scores well under
it. Dynamic scenes must be scored with MEF-SSIMd (see Can we trust the metrics?).

## Simulated camera motion (team study, 15 MEFB pairs)

Robust SPD-MEF is the method that suffers most from a small camera shift: at a 4 px
translation it falls from 0.956 to 0.745 MEF-SSIM unregistered (Mertens 0.973 → 0.867),
because its test reads the shift as motion and replaces most patches. ECC registration
before fusion brings it back to 0.954. Camera shake needs alignment, not deghosting.

## Implications

- For a hand-held bracket with moving people: register first (global motion), then use
  robust SPD-MEF only where something genuinely moved.
- The reference should be chosen for the moving content as well as for exposure (a frame
  where the subject is present and sharp).
- The consistency test's thresholds are a static-versus-motion trade-off (see
  Hyperparameters): loosening it to 0.6 lets some ghosts through on these scenes.
