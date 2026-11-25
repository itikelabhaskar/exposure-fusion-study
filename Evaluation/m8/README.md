# Single-sample misalignment pilot

DESIGN.md fixes conventions before measurements. Pure array operations live in
mef.align; pilot.py will regenerate raw results, tables and figures under results/m8
and Evaluation/m8. REPORT.md will state limits and retain failures.

```sh
uv run python Evaluation/m8/pilot.py registration
uv run python Evaluation/m8/fusion_pilot.py
```

First command regenerates the registration table and freezes preprocessing before
fusion. Second regenerates the four-arm deviation/diagnostic table and two PNGs.
Five fixed seeds and the schedule are in pilot.toml; full arrays and matrices stay
in ignored results/m8. Failure identities remain flagged. PSNR/SSIM throughout
mean deviation from the aligned fusion. See DESIGN.md for exact definitions.

[REPORT.md](REPORT.md) gives the plain-language entry point, provenance and limits;
REGISTRATION.md and PILOT.md are generated tables. Full M8/CO5 remains open.
