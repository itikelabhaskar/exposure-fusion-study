# Exposure Atlas

Open `results/atlas/index.html` in the prepared checkout. The viewer starts on Campus with linked Mertens and robust SPD-MEF images. The scene library contains 100 MEFB pairs, 30 SICE sequences and 20 DeghostingIQA sequences.

Open **How each result was made** from the comparison controls to see that scene's intermediate maps, equations, and scores for Mertens, SPD-MEF robust, or SPD-MEF baseline.

Open **Ablations** for the Mertens study across 30 benchmark scenes. The study page includes paired results and links to full-resolution comparisons. Tested scenes also have a **Mertens ablations** view with scores for every tested setting.

Every SICE scene has an **Exposure count** view: the scene fused from 2, 3 or all 5 exposures by each method, every result scored with MEF-SSIM against all five exposures. Link to it directly with `#sice/<scene>/exposures`, for example `#sice/P1_115/exposures`.

For slide 37 of the talk (the live demo), run this command from the repository root. The slide opens the viewer at `http://127.0.0.1:8020/`.

```sh
uv run python -m http.server 8020 --bind 127.0.0.1 --directory results/atlas
```

On a fresh checkout, follow the [presentation viewer setup](../Project%20Report/REPRODUCE.md#presentation-viewer) to prepare the inputs, scene runs and camera-shake results. Then run `uv run python scripts/build_atlas.py`. The builder packages the interface in this directory with the full-resolution images and local font. To present offline on another laptop, copy the complete generated `results/atlas/` folder and open its index file.
