# Fixed-crop depth diagnostics

One author sample; four frozen 64x64 crops. Each crop cell is mean / population
SD / near-white percent (mean RGB >=0.98), after channel-wise display clipping.
Whole mean is the same mean-RGB intensity. No metric here ranks image quality.

| Total levels | Highlight | Shadow | Texture | Static edge | Whole mean |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.5422 / 0.1568 / 0.05% | 0.3885 / 0.1559 / 0.00% | 0.4772 / 0.1582 / 0.51% | 0.4820 / 0.1473 / 0.00% | 0.4736 |
| 2 | 0.5427 / 0.1510 / 0.00% | 0.3881 / 0.1538 / 0.00% | 0.4763 / 0.1262 / 0.00% | 0.4814 / 0.1290 / 0.00% | 0.4736 |
| 3 | 0.5454 / 0.1647 / 0.00% | 0.3866 / 0.1564 / 0.00% | 0.4744 / 0.1366 / 0.00% | 0.4793 / 0.1411 / 0.00% | 0.4735 |
| 4 | 0.5573 / 0.1821 / 0.07% | 0.3819 / 0.1584 / 0.00% | 0.4709 / 0.1544 / 0.00% | 0.4732 / 0.1587 / 0.00% | 0.4732 |
| 5 | 0.5929 / 0.2112 / 0.71% | 0.3722 / 0.1624 / 0.00% | 0.4612 / 0.1691 / 0.00% | 0.4560 / 0.1745 / 0.00% | 0.4727 |
| 6 | 0.6751 / 0.2345 / 20.75% | 0.3508 / 0.1650 / 0.00% | 0.4371 / 0.1823 / 0.00% | 0.4164 / 0.1812 / 0.00% | 0.4730 |
| 7 | 0.7674 / 0.1953 / 29.91% | 0.3228 / 0.1624 / 0.00% | 0.4457 / 0.2038 / 0.00% | 0.3643 / 0.1736 / 0.00% | 0.4750 |
| 8 | 0.8018 / 0.1755 / 32.91% | 0.2833 / 0.1616 / 0.00% | 0.4944 / 0.2182 / 0.00% | 0.3864 / 0.1758 / 0.00% | 0.4806 |
| 9 | 0.8453 / 0.1505 / 38.45% | 0.2140 / 0.1561 / 0.00% | 0.5236 / 0.2204 / 0.00% | 0.4177 / 0.1771 / 0.00% | 0.4881 |
| 10 | 0.9026 / 0.1126 / 48.46% | 0.1502 / 0.1409 / 0.00% | 0.5912 / 0.2225 / 1.00% | 0.4853 / 0.1782 / 0.00% | 0.5164 |

Default: eight levels; maximum: ten (smaller dimension reaches one pixel).
Raw/unclipped counterparts, per-depth runtime and complete provenance:
results/m2/depth_diagnostics.json (ignored).
Execution commit: 0f89e21843de8096291f88661e8a7ecff5ca6ae2; dirty: True;
UTC: 2026-11-06T17:42:41.030613+00:00; source SHA-256:
7071bda9cbb1426b17cebca17f2baeeac0d7f55997cc7b5e5407fecbb72f265d.
Regenerate: uv run python Evaluation/m2/depth_diagnostics.py
