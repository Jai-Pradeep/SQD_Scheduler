# Headroom at per-geometry relative targets (54/81 runs; PRELIMINARY)

Tier 1 = offline per-geometry oracle: **uses the reference energy, not implementable, an upper bound**. Tier 2 = best shared fixed setting (implementable, chosen in-sample). Tier 3 = shared setting + observable stopping rule (implementable, telemetry only at run time; replayed). Targets are evaluation-only yardsticks built from the reference and the whole grid.

**Targets used (mHa)**

| target | N2_1.00 | N2_1.30 | N2_2.00 |
|---|---|---|---|
| best+1 | 8.92 | 8.39 | 27.74 |
| best+2 | 9.92 | 9.39 | 28.74 |
| best+3 | 10.92 | 10.39 | 29.74 |
| best+5 | 12.92 | 12.39 | 31.74 |
| frac 0.5 | 12.12 | 13.65 | 38.98 |
| frac 0.75 | 10.02 | 10.52 | 32.86 |
| frac 0.9 | 8.76 | 8.64 | 29.19 |

## Cost metric: core-seconds [measured]

| target | tier 1 total (offline oracle, not implementable) | tier 2 total (shared fixed) | headroom 1 vs 2 (in-sample) | LOO tier-2 on held geometry | tier 3 total (telemetry-only stopping) | share of headroom recovered by tier 3 |
|---|---|---|---|---|---|---|
| best+1 | 871 | 2602 (100k shots, b=1000, K=4, t=8) | **67%** | N2_1.00: met; N2_1.30: MISSED (10.4); N2_2.00: met | 3200 (100k, b=1000, K=4, delta=0.3; stop t=7/10/10) | -35% |
| best+2 | 481 | 630 (100k shots, b=1000, K=1, t=8) | **24%** | N2_1.00: met; N2_1.30: MISSED (10.4); N2_2.00: MISSED (33.9) | 693 (100k, b=1000, K=1, delta=0.3; stop t=9/9/8) | -42% |
| best+3 | 317 | 537 (100k shots, b=1000, K=1, t=7) | **41%** | N2_1.00: met; N2_1.30: MISSED (10.9); N2_2.00: MISSED (34.1) | 693 (100k, b=1000, K=1, delta=0.3; stop t=9/9/8) | -71% |
| best+5 | 170 | 264 (100k shots, b=1000, K=1, t=4) | **36%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (36.0) | 217 (100k, b=1000, K=1, delta=3.0; stop t=3/3/4) | 50% |
| frac 0.5 | 66 | 84 (50k shots, b=1000, K=1, t=2) | **22%** | N2_1.00: met; N2_1.30: met; N2_2.00: met | 157 (50k, b=1000, K=1, delta=3.0; stop t=3/4/3) | -400% |
| frac 0.75 | 309 | 443 (100k shots, b=1000, K=1, t=6) | **30%** | N2_1.00: met; N2_1.30: MISSED (10.9); N2_2.00: met | 693 (100k, b=1000, K=1, delta=0.3; stop t=9/9/8) | -185% |
| frac 0.9 | 858 | 2171 (100k shots, b=1000, K=4, t=7) | **60%** | N2_1.00: met; N2_1.30: MISSED (9.5); N2_2.00: met | 3200 (100k, b=1000, K=4, delta=0.3; stop t=7/10/10) | -78% |

## Cost metric: QPU-seconds [modeled]

| target | tier 1 total (offline oracle, not implementable) | tier 2 total (shared fixed) | headroom 1 vs 2 (in-sample) | LOO tier-2 on held geometry | tier 3 total (telemetry-only stopping) | share of headroom recovered by tier 3 |
|---|---|---|---|---|---|---|
| best+1 | 56 | 66 (100k shots, b=1000, K=4, t=8) | **15%** | N2_1.00: met; N2_1.30: MISSED (9.2); N2_2.00: met | 66 (100k, b=1000, K=4, delta=0.1; stop t=10/10/10) | 0% |
| best+2 | 40 | 66 (100k shots, b=1000, K=2, t=9) | **39%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (33.9) | 66 (100k, b=1000, K=2, delta=0.1; stop t=10/10/10) | 0% |
| best+3 | 40 | 66 (100k shots, b=1000, K=2, t=9) | **39%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (34.1) | 66 (100k, b=1000, K=2, delta=0.1; stop t=10/10/10) | 0% |
| best+5 | 40 | 66 (100k shots, b=1000, K=2, t=9) | **39%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (34.1) | 66 (100k, b=500, K=2, delta=0.1; stop t=10/10/10) | 0% |
| frac 0.5 | 30 | 36 (50k shots, b=1000, K=1, t=7) | **17%** | N2_1.00: met; N2_1.30: met; N2_2.00: met | 36 (50k, b=1000, K=4, delta=0.1; stop t=10/10/10) | 0% |
| frac 0.75 | 40 | 66 (100k shots, b=1000, K=2, t=9) | **39%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (34.1) | 66 (100k, b=1000, K=2, delta=0.1; stop t=10/10/10) | 0% |
| frac 0.9 | 56 | 66 (100k shots, b=1000, K=4, t=8) | **15%** | N2_1.00: met; N2_1.30: MISSED (9.2); N2_2.00: met | 66 (100k, b=1000, K=4, delta=0.1; stop t=10/10/10) | 0% |

## Cost metric: time to result, s [measured wall; includes modeled QPU service waited in real time]

| target | tier 1 total (offline oracle, not implementable) | tier 2 total (shared fixed) | headroom 1 vs 2 (in-sample) | LOO tier-2 on held geometry | tier 3 total (telemetry-only stopping) | share of headroom recovered by tier 3 |
|---|---|---|---|---|---|---|
| best+1 | 475 | 749 (100k shots, b=1000, K=4, t=8) | **37%** | N2_1.00: met; N2_1.30: MISSED (10.4); N2_2.00: met | 903 (100k, b=1000, K=4, delta=0.3; stop t=7/10/10) | -56% |
| best+2 | 375 | 428 (100k shots, b=1000, K=4, t=5) | **12%** | N2_1.00: met; N2_1.30: met; N2_2.00: met | 428 (100k, b=1000, K=4, delta=1.0; stop t=5/5/5) | 0% |
| best+3 | 295 | 330 (100k shots, b=1000, K=4, t=4) | **11%** | N2_1.00: met; N2_1.30: met; N2_2.00: met | 317 (100k, b=1000, K=4, delta=3.0; stop t=3/4/4) | 36% |
| best+5 | 145 | 181 (100k shots, b=1000, K=4, t=2) | **20%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (36.5) | 295 (100k, b=1000, K=1, delta=3.0; stop t=3/3/4) | -317% |
| frac 0.5 | 106 | 124 (50k shots, b=1000, K=1, t=2) | **15%** | N2_1.00: met; N2_1.30: met; N2_2.00: met | 199 (50k, b=1000, K=1, delta=3.0; stop t=3/4/3) | -406% |
| frac 0.75 | 225 | 330 (100k shots, b=1000, K=4, t=4) | **32%** | N2_1.00: MISSED (10.0); N2_1.30: met; N2_2.00: met | 428 (100k, b=1000, K=4, delta=1.0; stop t=5/5/5) | -93% |
| frac 0.9 | 426 | 637 (100k shots, b=1000, K=4, t=7) | **33%** | N2_1.00: met; N2_1.30: MISSED (8.7); N2_2.00: met | 903 (100k, b=1000, K=4, delta=0.3; stop t=7/10/10) | -126% |

## Caveats
- One seed per configuration; 'best' per geometry is biased low, so targets near it reward lucky runs.
- 3 geometries of one molecule; in-sample selection for tiers 2 and 3; LOO uses 2 geometries to pick a setting.
- Single-job runs; no contention.
