# Headroom at per-geometry relative targets (21/81 runs; PRELIMINARY)

Tier 1 = offline per-geometry oracle: **uses the reference energy, not implementable, an upper bound**. Tier 2 = best shared fixed setting (implementable, chosen in-sample). Tier 3 = shared setting + observable stopping rule (implementable, telemetry only at run time; replayed). Targets are evaluation-only yardsticks built from the reference and the whole grid.

**Targets used (mHa)**

| target | N2_1.00 | N2_1.30 | N2_2.00 |
|---|---|---|---|
| best+1 | 11.19 | 9.53 | 32.98 |
| best+2 | 12.19 | 10.53 | 33.98 |
| best+3 | 13.19 | 11.53 | 34.98 |
| best+5 | 15.19 | 13.53 | 36.98 |
| frac 0.5 | 13.98 | 16.42 | 42.34 |
| frac 0.75 | 12.09 | 12.48 | 37.16 |
| frac 0.9 | 10.95 | 10.11 | 34.05 |

## Cost metric: core-seconds [measured]

| target | tier 1 total (offline oracle, not implementable) | tier 2 total (shared fixed) | headroom 1 vs 2 (in-sample) | LOO tier-2 on held geometry | tier 3 total (telemetry-only stopping) | share of headroom recovered by tier 3 |
|---|---|---|---|---|---|---|
| best+1 | 775 | no shared setting meets all targets | - | - | no setting meets all targets | no setting meets all targets |
| best+2 | 547 | no shared setting meets all targets | - | - | no setting meets all targets | no setting meets all targets |
| best+3 | 301 | no shared setting meets all targets | - | - | no setting meets all targets | no setting meets all targets |
| best+5 | 165 | 212 (100k shots, b=500, K=1, t=6) | **22%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (37.2) | 254 (50k, b=500, K=1, delta=1.0; stop t=4/7/9) | -87% |
| frac 0.5 | 100 | 118 (100k shots, b=500, K=1, t=4) | **15%** | N2_1.00: MISSED (14.2); N2_1.30: met; N2_2.00: met | 275 (100k, b=500, K=1, delta=1.0; stop t=6/7/8) | -867% |
| frac 0.75 | 230 | 319 (100k shots, b=500, K=1, t=8) | **28%** | N2_1.00: MISSED (13.0); N2_1.30: MISSED (12.8); N2_2.00: met | 391 (50k, b=500, K=1, delta=0.3; stop t=10/10/9) | -80% |
| frac 0.9 | 590 | no shared setting meets all targets | - | - | no setting meets all targets | no setting meets all targets |

## Cost metric: QPU-seconds [modeled]

| target | tier 1 total (offline oracle, not implementable) | tier 2 total (shared fixed) | headroom 1 vs 2 (in-sample) | LOO tier-2 on held geometry | tier 3 total (telemetry-only stopping) | share of headroom recovered by tier 3 |
|---|---|---|---|---|---|---|
| best+1 | 46 | no shared setting meets all targets | - | - | no setting meets all targets | no setting meets all targets |
| best+2 | 46 | no shared setting meets all targets | - | - | no setting meets all targets | no setting meets all targets |
| best+3 | 40 | no shared setting meets all targets | - | - | no setting meets all targets | no setting meets all targets |
| best+5 | 24 | 36 (50k shots, b=500, K=4, t=10) | **33%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (44.0) | 36 (50k, b=500, K=4, delta=0.1; stop t=10/10/10) | 0% |
| frac 0.5 | 30 | 36 (50k shots, b=500, K=4, t=4) | **17%** | N2_1.00: met; N2_1.30: met; N2_2.00: met | 36 (50k, b=500, K=2, delta=0.1; stop t=10/10/10) | 0% |
| frac 0.75 | 30 | 36 (50k shots, b=500, K=4, t=10) | **17%** | N2_1.00: met; N2_1.30: met; N2_2.00: met | 36 (50k, b=500, K=4, delta=0.1; stop t=10/10/10) | 0% |
| frac 0.9 | 46 | no shared setting meets all targets | - | - | no setting meets all targets | no setting meets all targets |

## Cost metric: time to result, s [measured wall; includes modeled QPU service waited in real time]

| target | tier 1 total (offline oracle, not implementable) | tier 2 total (shared fixed) | headroom 1 vs 2 (in-sample) | LOO tier-2 on held geometry | tier 3 total (telemetry-only stopping) | share of headroom recovered by tier 3 |
|---|---|---|---|---|---|---|
| best+1 | 472 | no shared setting meets all targets | - | - | no setting meets all targets | no setting meets all targets |
| best+2 | 365 | no shared setting meets all targets | - | - | no setting meets all targets | no setting meets all targets |
| best+3 | 280 | no shared setting meets all targets | - | - | no setting meets all targets | no setting meets all targets |
| best+5 | 189 | 251 (50k shots, b=500, K=4, t=5) | **24%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (37.7) | 223 (50k, b=500, K=4, delta=3.0; stop t=3/4/6) | 45% |
| frac 0.5 | 134 | 143 (50k shots, b=500, K=4, t=3) | **6%** | N2_1.00: met; N2_1.30: met; N2_2.00: MISSED (43.8) | 199 (50k, b=500, K=2, delta=3.0; stop t=4/5/4) | -661% |
| frac 0.75 | 229 | 310 (50k shots, b=500, K=4, t=6) | **26%** | N2_1.00: MISSED (12.1); N2_1.30: met; N2_2.00: MISSED (40.5) | 332 (50k, b=500, K=4, delta=1.0; stop t=6/7/6) | -28% |
| frac 0.9 | 418 | no shared setting meets all targets | - | - | no setting meets all targets | no setting meets all targets |

## Caveats
- One seed per configuration; 'best' per geometry is biased low, so targets near it reward lucky runs.
- 3 geometries of one molecule; in-sample selection for tiers 2 and 3; LOO uses 2 geometries to pick a setting.
- Single-job runs; no contention.
