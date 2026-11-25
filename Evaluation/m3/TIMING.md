# Warm CPU timings — one unique three-exposure sample

Five repeats after one warm-up per configuration; mean ± sample SD (ddof=1).
No resize; 1024×690 (0.70656 MP/image). Timing excludes I/O/render/save.

| Variant | p | N | Stride | Seconds | Seconds / MP |
|---|---:|---:|---:|---:|---:|
| baseline | 1 | 21 | 2 | 0.69805 ± 0.07017 | 0.98795 ± 0.09931 |
| baseline | 4 | 21 | 2 | 0.74500 ± 0.15554 | 1.05441 ± 0.22013 |
| baseline | 8 | 21 | 2 | 0.67168 ± 0.12724 | 0.95064 ± 0.18008 |
| baseline | 4 | 11 | 2 | 0.70038 ± 0.23096 | 0.99126 ± 0.32689 |
| baseline | 4 | 31 | 2 | 0.92185 ± 0.21780 | 1.30470 ± 0.30826 |
| robust | 1 | 21 | 2 | 1.79787 ± 0.22626 | 2.54454 ± 0.32023 |
| robust | 4 | 21 | 2 | 2.17186 ± 0.57174 | 3.07384 ± 0.80919 |
| robust | 8 | 21 | 2 | 2.15380 ± 0.84172 | 3.04828 ± 1.19129 |
| robust | 4 | 11 | 2 | 1.26027 ± 0.14368 | 1.78367 ± 0.20335 |
| robust | 4 | 31 | 2 | 1.51712 ± 0.14819 | 2.14719 ± 0.20974 |

Full hardware/versions/config/source/input provenance and raw timing samples:
results/m3/demonstrations.json. Outputs are demonstrations, not quality rankings.
Regenerate: uv run python Evaluation/m3/make_figures.py
