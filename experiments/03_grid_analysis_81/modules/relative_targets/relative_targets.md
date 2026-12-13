# Headroom at per-geometry relative targets (81/81 runs; COMPLETE)

Tier 1 = offline per-geometry oracle: **uses the reference energy, not implementable, an upper bound**. Tier 2 = best shared fixed setting (implementable, chosen in-sample). Tier 3 = shared setting + observable stopping rule (implementable, telemetry only at run time; replayed). Targets are evaluation-only yardsticks built from the reference and the whole grid.

**Targets used (mHa)**

| target | N2_1.00 | N2_1.30 | N2_2.00 |
|---|---|---|---|
| best+1 | 8.61 | 6.05 | 27.32 |
| best+2 | 9.61 | 7.05 | 28.32 |
| best+3 | 10.61 | 8.05 | 29.32 |
| best+5 | 12.61 | 10.05 | 31.32 |
| frac 0.5 | 11.73 | 10.43 | 37.63 |
| frac 0.75 | 9.67 | 7.74 | 31.98 |
| frac 0.9 | 8.43 | 6.13 | 28.59 |

## Cost metric: core-seconds [measured]

| target | tier 1 total (offline oracle, not implementable) | tier 2 total (shared fixed) | headroom 1 vs 2 (in-sample) | LOO tier-2 on held geometry | tier 3 total (telemetry-only stopping) | share of headroom recovered by tier 3 |
|---|---|---|---|---|---|---|
| best+1 | 901 | 2183 (100k shots, b=2000, K=2, t=10) | **59%** | N2_1.00: met; N2_1.30: MISSED (9.0); N2_2.00: met | 1659 (100k, b=2000, K=2, delta=0.1; stop t=4/10/8) | 41% |
| best+2 | 595 | 1048 (100k shots, b=2000, K=1, t=10) | **43%** | N2_1.00: met; N2_1.30: MISSED (9.3); N2_2.00: met | 788 (100k, b=2000, K=1, delta=0.3; stop t=5/10/7) | 57% |
| best+3 | 332 | 580 (100k shots, b=2000, K=1, t=6) | **43%** | N2_1.00: met; N2_1.30: MISSED (9.9); N2_2.00: met | 788 (100k, b=2000, K=1, delta=0.3; stop t=5/10/7) | -83% |
| best+5 | 105 | 257 (100k shots, b=2000, K=1, t=3) | **59%** | N2_1.00: met; N2_1.30: MISSED (10.7); N2_2.00: MISSED (36.0) | 257 (100k, b=2000, K=1, delta=3.0; stop t=3/3/3) | 0% |
| frac 0.5 | 68 | 189 (50k shots, b=2000, K=1, t=3) | **64%** | N2_1.00: met; N2_1.30: MISSED (13.3); N2_2.00: met | 189 (50k, b=2000, K=1, delta=3.0; stop t=3/3/3) | 0% |
| frac 0.75 | 373 | 693 (100k shots, b=2000, K=1, t=7) | **46%** | N2_1.00: met; N2_1.30: MISSED (10.7); N2_2.00: MISSED (34.0) | 788 (100k, b=2000, K=1, delta=0.3; stop t=5/10/7) | -30% |
| frac 0.9 | 891 | 2183 (100k shots, b=2000, K=2, t=10) | **59%** | N2_1.00: met; N2_1.30: MISSED (9.3); N2_2.00: met | 1659 (100k, b=2000, K=2, delta=0.1; stop t=4/10/8) | 41% |

## Cost metric: QPU-seconds [modeled]

| target | tier 1 total (offline oracle, not implementable) | tier 2 total (shared fixed) | headroom 1 vs 2 (in-sample) | LOO tier-2 on held geometry | tier 3 total (telemetry-only stopping) | share of headroom recovered by tier 3 |
|---|---|---|---|---|---|---|
| best+1 | 56 | 66 (100k shots, b=2000, K=4, t=9) | **15%** | N2_1.00: met; N2_1.30: met; N2_2.00: met | 66 (100k, b=2000, K=2, delta=0.1; stop t=4/10/8) | 0% |
| best+2 | 46 | 66 (100k shots, b=2000, K=4, t=9) | **30%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (33.9) | 66 (100k, b=2000, K=2, delta=0.1; stop t=4/10/8) | 0% |
| best+3 | 40 | 66 (100k shots, b=2000, K=4, t=9) | **39%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (33.9) | 66 (100k, b=1000, K=4, delta=0.1; stop t=10/10/10) | 0% |
| best+5 | 40 | 66 (100k shots, b=2000, K=4, t=9) | **39%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (34.1) | 66 (100k, b=1000, K=1, delta=0.1; stop t=10/10/10) | 0% |
| frac 0.5 | 30 | 36 (50k shots, b=1000, K=1, t=7) | **17%** | N2_1.00: met; N2_1.30: met; N2_2.00: met | 36 (50k, b=1000, K=2, delta=0.1; stop t=7/10/10) | 0% |
| frac 0.75 | 40 | 66 (100k shots, b=2000, K=4, t=9) | **39%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (33.9) | 66 (100k, b=2000, K=2, delta=0.1; stop t=4/10/8) | 0% |
| frac 0.9 | 56 | 66 (100k shots, b=2000, K=4, t=9) | **15%** | N2_1.00: met; N2_1.30: met; N2_2.00: met | 66 (100k, b=2000, K=2, delta=0.1; stop t=4/10/8) | 0% |

## Cost metric: time to result, s [measured wall; includes modeled QPU service waited in real time]

| target | tier 1 total (offline oracle, not implementable) | tier 2 total (shared fixed) | headroom 1 vs 2 (in-sample) | LOO tier-2 on held geometry | tier 3 total (telemetry-only stopping) | share of headroom recovered by tier 3 |
|---|---|---|---|---|---|---|
| best+1 | 623 | 1071 (100k shots, b=2000, K=4, t=8) | **42%** | N2_1.00: met; N2_1.30: MISSED (7.6); N2_2.00: met | 923 (100k, b=2000, K=2, delta=0.1; stop t=4/10/8) | 33% |
| best+2 | 376 | 779 (100k shots, b=2000, K=4, t=6) | **52%** | N2_1.00: met; N2_1.30: MISSED (8.0); N2_2.00: met | 879 (100k, b=2000, K=1, delta=0.3; stop t=5/10/7) | -25% |
| best+3 | 288 | 436 (100k shots, b=2000, K=2, t=4) | **34%** | N2_1.00: met; N2_1.30: MISSED (8.5); N2_2.00: MISSED (36.0) | 477 (100k, b=2000, K=2, delta=1.0; stop t=4/4/5) | -28% |
| best+5 | 148 | 238 (100k shots, b=2000, K=2, t=2) | **38%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (36.5) | 317 (100k, b=1000, K=4, delta=3.0; stop t=3/4/4) | -89% |
| frac 0.5 | 111 | 184 (50k shots, b=2000, K=2, t=2) | **40%** | N2_1.00: met; N2_1.30: MISSED (13.4); N2_2.00: met | 232 (50k, b=2000, K=1, delta=3.0; stop t=3/3/3) | -65% |
| frac 0.75 | 254 | 506 (100k shots, b=2000, K=4, t=4) | **50%** | N2_1.00: met; N2_1.30: MISSED (9.2); N2_2.00: met | 568 (100k, b=2000, K=4, delta=1.0; stop t=3/5/5) | -24% |
| frac 0.9 | 622 | 1071 (100k shots, b=2000, K=4, t=8) | **42%** | N2_1.00: met; N2_1.30: MISSED (8.0); N2_2.00: met | 923 (100k, b=2000, K=2, delta=0.1; stop t=4/10/8) | 33% |

## Caveats
- One seed per configuration; 'best' per geometry is biased low, so targets near it reward lucky runs.
- 3 geometries of one molecule; in-sample selection for tiers 2 and 3; LOO uses 2 geometries to pick a setting.
- Single-job runs; no contention.
