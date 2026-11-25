# Visual QA log

What was looked at, by eye, and what was seen (PROTOCOL.md section 2, "Visual"). The images are
the generated galleries in `Evaluation/<study>/figures/` and the contact sheets in
`results/visual/<study>/`. Observations are recorded as seen, including unflattering ones.

## Inputs and crops (P1, 2026-11-11)

- All 20 DeghostingIQA moving-boundary crops (`results/crops/motion_all.png`): each lands on
  a moving person or object (walking people, waves, a horse's head, a ball, a puppet,
  wind-blown leaves). None lands on a static region.
- Sample MEFB and SICE crop sheets (Lighthouse, P1_8): highlights on clouds and the sky,
  shadows on dark ground, texture on detail, edges on large bright/dark boundaries
  (horizon, lighthouse against the sky).

## Implementation checks (P2-P3, 2026-11-12)

- Two-pair runner audit (`building`): Mertens and baseline SPD-MEF look natural; robust
  SPD-MEF looks close to the darker exposure, matching its low MEF-SSIM on that pair.
- Validation heat maps (`Evaluation/validation/figures/`): Mertens-vs-authors differences are
  isolated single pixels, consistent with the epsilon-dominated weights explained in round 1.

## Static comparison (P4, 2026-11-12)

- Largest baseline-vs-Mertens disagreements and the lowest-scoring pairs per method:
  - Robust SPD-MEF's worst pairs show **false colour**: a green/magenta shift on the church
    interior, blocky coloured noise on the window/painting scene, speckles in the saturated
    candle flame, blue fringes on the shop front. These come from replacing rejected patches
    with a histogram-matched latent patch. Mertens and the baseline show none of this on the
    same pairs.
  - On the balloon pair robust SPD-MEF also leaves a bright fringe along a balloon's edge.
  - Baseline SPD-MEF can look flatter or more washed out than Mertens while scoring higher
    (bright sunset pairs): MEF-SSIM rewards preserved structure more than appearance.
  - Mertens' lowest-scoring pairs (balloons against the sun, a dark statue) look plausible;
    they keep more of the dark exposure's mood, with less recovered shadow detail.
- Highlight crops: Mertens and the baseline keep detail in flames and sunsets; robust
  SPD-MEF over-brightens the sunset and adds colour speckle in the flame.

## Misalignment (P5, 2026-11-12)

- Curves (`Evaluation/misalignment/figures/curves.png`): unregistered scores fall steadily with
  the shift and rotation; the registered arms stay flat at their zero-magnitude level.
- Double edges, Bathtub at 4 px (`double_edges.jpg`): raw fusion doubles the thin branches
  and their shadows for Mertens and the SPD-MEF baseline; robust SPD-MEF suppresses the
  doubling by falling back to one exposure, which flattens those regions. ECC-registered
  and common-motion control rows look like the clean fusion.

## Dynamic scenes (P6, 2026-11-12)

- Moving-boundary crops (`Evaluation/dynamic/figures/ghosting.jpg`; Horse, Puppets, Tate3,
  YWFusionopolis): Mertens and baseline SPD-MEF show strong ghosting, with semi-transparent
  copies of the horse's head, the ball, the walking man and the woman. Robust SPD-MEF shows
  one clean instance, taken from its reference exposure; where the moving object is absent
  in that exposure, it is absent from the result.
- Per-scene scores: robust SPD-MEF is at or near the top of the database's nine methods on
  every scene; Mertens and the baseline sit at the bottom of that range.

## Exposure count and selection, ablations (P7-P8, 2026-11-12)

- Exposure curves: two exposures are clearly worst, five best; the dark-end triple is the
  weakest selection. The figure joins only the count results with lines.
- Depth curves: mean MEF-SSIM rises with every added pyramid level on both datasets, but
  not in every scene (a shallower depth beats the default on a few MEFB scenes: see the
  ablation report's win counts); per-pixel blending (1 level) is far worse. Checked on Church (depth 1, 4 and default): at depth 1
  the output is speckled and blotchy (dotted noise on the floor, mottled vaulting) where
  neighbouring pixels come from different exposures; depth 4 is much smoother; the default
  is clean. This is the artefact pyramid blending exists to remove (Mertens et al.).

## Additional evidence after review 2 (2026-11-12)

- Contact sheets now exist for every pair or scene of the static, misalignment, dynamic and
  exposure studies (`results/visual/<study>/`, dashboard). Every sheet was generated; the
  galleries below were opened and read.
- Dynamic, robust SPD-MEF's own four lowest-scoring scenes (`robust_worst.jpg`; NoiseCam,
  Office, Lady, ProfJeonEigth): still free of ghosts. They are dark or noisy scenes, and in
  Office it drops the moving person entirely, because its reference exposure lacks them.
  Mertens and the baseline ghost on the same scenes (ProfJeonEigth: three overlapping copies).
  (Corrected 2026-11-30: the scene list and the example now match `robust_worst.jpg`.)
- Exposure, each method's two lowest-scoring five-exposure outputs (`lowest_five.jpg`): all
  methods put a glow around the bright ring lamp; robust SPD-MEF adds an orange-yellow halo
  artefact there (a new failure case); the outdoor coast and building scenes look plausible
  next to their references.
- Ablation, highlight crops across depth for the two scenes per dataset with the largest
  increase (`highlights_by_depth.jpg`): deeper pyramids brighten and wash out the lamp ring,
  the sky and haze. These are the most-affected scenes by construction; the report gives the
  per-scene counts (several scenes do not change).
- The SICE subset includes outdoor scenes (a field and sunset, houses, a rocky landscape,
  a coast), contrary to an earlier "indoor tripod" description, which is corrected.

## Retrospective QA sample after review 3 (2026-11-12)

Chosen after the results existed, by the fixed rule in `scripts/visual_qa_sample.py`: per
study, the lowest- and highest-scoring scene and case for every method (ablation: scenes
for the default and depth 1, cases per setting family), three random scenes (seed 0), and
every failed case. The list with scores is `VISUAL_QA_SAMPLE.md`; the sheets are stacked,
one labelled row per scene or case, in `results/visual/qa/<study>.jpg` and
`<study>_cases.jpg`. Every row was opened (tall montages also cropped to full size, and
the lowest misalignment case rendered larger) and is described below. Ablation contact
sheets were added for every scene for this check.

Limits of this sample: ablation extremes are taken per setting family (depth, cues,
exponents), not for each of the 41 settings; scene and case rows are whole-image
thumbnails, not 1:1 crops (the 1:1 galleries in the study reports cover the failure types);
and the sample was drawn after the results, so it checks them rather than being a
prospectively frozen selection.

### Scenes

- **Static** (columns: dark, bright, Mertens, baseline, robust). Highest scorers
  (ArtistPalette, disney2, Land) look natural and nearly identical across methods. Mertens'
  lowest (sculpture) is plausible, with a darker floor. Baseline's lowest (Chair) is bright
  and warm with saturated lamps, like the other two. Robust's lowest (road) is washed out
  and pastel. Random draw Mask: robust SPD-MEF turns the costumed figure's dress green,
  another false-colour case; Sky and buildingRoad look plausible for all three.
- **Misalignment** (rows: clean, raw 4 px, ECC, control). Studio is every method's lowest:
  robust SPD-MEF adds a magenta fringe along the window frame and lamp in every row,
  including the clean one, so that loss is the method's own, not the shift's. Random draws:
  Ostrow, robust renders the sunset as saturated, posterised yellow blobs in all rows;
  Stream, robust leaves blocky patches and a small dark square in the water, and the three
  methods differ strongly in how bright the water is; Office, all three give a bright,
  washed-out room, and robust renders the foliage outside the window as saturated yellow
  blotches in every row. YellowHall and hongkong_02 (highest) look clean. At thumbnail
  scale the 4 px doubling is not visible; the cases below and the 1:1 double-edge gallery
  show it.
- **Dynamic** (Mertens, baseline, robust). Lady, Readingman, NoiseCam and Puppets: Mertens
  and the baseline show semi-transparent copies of the moving arm, the walking people and a
  floating face; robust SPD-MEF shows one instance each. Cliff, Llandudno and
  SculptureGarden (little motion) look clean for all three. NoiseCam (lowest for Mertens and
  robust) is dark and noisy in every output. The failed case is the disclosed unreadable
  database file (Wroclav, Pece10).
- **Exposure** (columns: two, three, five, close, dark, bright). The two-exposure set (only
  the darkest and brightest frames) gives a flat, grey, washed-out image for every method in
  P1_95, P1_332, P1_344 and P1_99, but not in P1_22, which looks the same in every set, and
  not in P1_309, which is bright with a blob instead. So two extreme exposures can, not
  always, give this. A plausible reading for Mertens is that both frames are badly exposed,
  so neither weight dominates and the result tends to their average; this was not measured,
  and SPD-MEF's patch decomposition is not explained by it. The dark-end triple is much
  darker only in P1_309; elsewhere it looks close to the others. Robust's lowest (P1_309,
  the ring lamp) shows a large orange and white blob around the lamp in its two-exposure
  output.
- **Ablation** (depth 1, 2, 4, 6; contrast, saturation, exposedness only; default). Depth 1
  and 2 turn every sampled scene into a posterised patchwork of exposures (P1_309, P1_22,
  P1_173, P1_337, WillyDesk, Cave); depth 4 is smoother but blotchy, depth 6 is close to the
  default. The building pair is the extreme: about 0.01 at depths 1-3 (a patchwork of the
  two exposures), 0.41 at depth 4. Each single-cue output looks close to the default,
  matching the small cue effects in the report.

### Cases (each beside the other methods for the same condition; ablation: the default)

- **Static and dynamic** cases are one per scene and method, so they are the scenes above:
  `sculpture--mertens`, `ArtistPalette--mertens`, `Chair--spd_baseline`,
  `disney2--spd_baseline`, `road--spd_robust`, `Land--spd_robust`; `NoiseCam--mertens`,
  `Cliff--mertens`, `Lady--spd_baseline`, `Llandudno--spd_baseline`, `NoiseCam--spd_robust`,
  `Llandudno--spd_robust`.
- **Misalignment.** Lowest for Mertens and the baseline, `Bathtub--raw-translation-4-s1701--mertens`
  and `Bathtub--raw-translation-4-s1701--spd_baseline`: faint doubled branches and shadows;
  robust on the same condition shows single branches with a blue tint. Lowest overall,
  `Knossos6--raw-translation-4-s1702--spd_robust` (0.41): sharp, with no doubling, but its
  tones are far from the clean fusion (darker, much more saturated foliage), as if taken
  mostly from one exposure; Mertens on the same condition is soft with doubled column edges.
  This is the "trades doubling for single-exposure regions" failure at its most extreme.
  Highest, `YellowHall--control-none-0-sx--mertens`, `YellowHall--control-none-0-sx--spd_robust`
  and `hongkong_02--sift-none-0-s1701--spd_baseline`: indistinguishable from the clean
  fusions.
- **Exposure.** Lowest for every method, `P1_95--two--mertens`, `P1_95--two--spd_baseline`
  and `P1_95--two--spd_robust` (about 0.37): flat grey images, nearly identical across the
  three methods. Highest, `P1_337--dark--mertens`, `P1_337--dark--spd_baseline` and
  `P1_337--dark--spd_robust`: natural and nearly identical.
- **Ablation.** `building--depth-1` (0.009): a per-pixel patchwork, black windows and pale
  speckles, against a normal default. `P1_126--depth-8`, `P1_22--cues-se` and
  `P1_22--exp-2-2-2` (highest per family) match the default. `P1_309--cues-c` (lowest cue
  setting, contrast only) is darker overall than the default; `building--exp-0.5-0.5-2`
  (lowest exponent setting) looks close to the default at thumbnail size.
