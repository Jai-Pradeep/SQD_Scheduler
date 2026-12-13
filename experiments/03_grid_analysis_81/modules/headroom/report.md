# Headroom analysis: grid_v1 (COMPLETE)

Generated 2026-12-13 20:58 by `python -m qcs.eval.headroom`. Grid code commit `70ef5ab` on `feat/runtime-error-cost`.

**Runs finished: 81/81.** Problem `n2_631g_fc` (16 orbitals). Single job per run, run sequentially, 4 cores available, 1 thread per batch, job seed [11] for every configuration.

Labels: **[measured]** classical wall clock, core-seconds, memory; **[modeled]** QPU time; **[derived]** errors vs exact (FCI) reference, frontiers, headroom. Nothing below is extrapolated; the *Limits* section lists what these numbers do not show.

| geometry | (shots, b, K) runs finished | configurations incl. t |
|---|---|---|
| N2_1.00 | 27 | 270 |
| N2_1.30 | 27 | 270 |
| N2_2.00 | 27 | 270 |

## 1. Error vs cost per geometry

Figure: `fig1_error_vs_core_seconds.png` (every configuration in gray, Pareto frontier in color) and `fig2_frontiers_by_metric.png` (frontiers for core-seconds, QPU-seconds, time to result). Full data: `curves.csv` (one row per configuration).

| geometry | lowest error mHa [derived] | at | core-s [measured] | QPU-s [modeled] | # configs within 1.6 mHa |
|---|---|---|---|---|---|
| N2_1.00 | 7.61 | 100k shots, b=2000, K=2, t=10 | 504 | 22 | 0 |
| N2_1.30 | 5.05 | 100k shots, b=2000, K=4, t=10 | 1980 | 22 | 0 |
| N2_2.00 | 26.32 | 100k shots, b=2000, K=1, t=10 | 346 | 22 | 0 |

**N2_1.00: core-seconds Pareto frontier**

| core-s [measured] | error mHa [derived] | configuration | QPU-s [modeled] | peak MB [measured] |
|---|---|---|---|---|
| 4 | 20.28 | 20k shots, b=500, K=1, t=1 | 6 | 11 |
| 5 | 17.78 | 50k shots, b=500, K=1, t=1 | 12 | 12 |
| 5 | 16.78 | 100k shots, b=500, K=1, t=1 | 22 | 13 |
| 9 | 15.85 | 20k shots, b=2000, K=1, t=1 | 6 | 23 |
| 11 | 12.73 | 50k shots, b=1000, K=1, t=1 | 12 | 26 |
| 17 | 11.19 | 50k shots, b=2000, K=1, t=1 | 12 | 42 |
| 21 | 9.88 | 100k shots, b=2000, K=1, t=1 | 22 | 49 |
| 48 | 8.56 | 100k shots, b=2000, K=1, t=2 | 22 | 63 |
| 75 | 8.05 | 100k shots, b=2000, K=1, t=3 | 22 | 66 |
| 103 | 7.99 | 100k shots, b=2000, K=1, t=4 | 22 | 69 |
| 131 | 7.89 | 100k shots, b=2000, K=1, t=5 | 22 | 69 |
| 160 | 7.86 | 100k shots, b=2000, K=1, t=6 | 22 | 69 |
| 189 | 7.84 | 100k shots, b=2000, K=1, t=7 | 22 | 69 |
| 219 | 7.82 | 100k shots, b=2000, K=1, t=8 | 22 | 69 |
| 251 | 7.77 | 100k shots, b=2000, K=1, t=9 | 22 | 69 |
| 283 | 7.70 | 100k shots, b=2000, K=1, t=10 | 22 | 69 |
| 368 | 7.68 | 100k shots, b=2000, K=2, t=8 | 22 | 63 |
| 434 | 7.65 | 100k shots, b=2000, K=2, t=9 | 22 | 63 |
| 504 | 7.61 | 100k shots, b=2000, K=2, t=10 | 22 | 63 |

**N2_1.30: core-seconds Pareto frontier**

| core-s [measured] | error mHa [derived] | configuration | QPU-s [modeled] | peak MB [measured] |
|---|---|---|---|---|
| 4 | 30.52 | 100k shots, b=500, K=1, t=1 | 22 | 11 |
| 6 | 24.32 | 20k shots, b=500, K=1, t=1 | 6 | 12 |
| 9 | 17.33 | 50k shots, b=1000, K=1, t=1 | 12 | 21 |
| 10 | 16.41 | 20k shots, b=1000, K=1, t=1 | 6 | 24 |
| 12 | 11.25 | 20k shots, b=2000, K=1, t=1 | 6 | 44 |
| 28 | 9.77 | 20k shots, b=2000, K=1, t=2 | 6 | 58 |
| 54 | 9.17 | 20k shots, b=2000, K=1, t=3 | 6 | 64 |
| 87 | 8.93 | 20k shots, b=2000, K=1, t=4 | 6 | 68 |
| 120 | 8.73 | 20k shots, b=2000, K=1, t=5 | 6 | 68 |
| 154 | 8.62 | 20k shots, b=2000, K=1, t=6 | 6 | 68 |
| 176 | 8.52 | 20k shots, b=2000, K=2, t=3 | 6 | 57 |
| 218 | 7.98 | 100k shots, b=2000, K=1, t=6 | 22 | 85 |
| 265 | 7.53 | 100k shots, b=2000, K=1, t=7 | 22 | 85 |
| 286 | 7.42 | 50k shots, b=2000, K=1, t=8 | 12 | 80 |
| 314 | 7.41 | 100k shots, b=2000, K=1, t=8 | 22 | 85 |
| 332 | 7.33 | 50k shots, b=2000, K=1, t=9 | 12 | 80 |
| 367 | 7.07 | 100k shots, b=2000, K=1, t=9 | 22 | 85 |
| 419 | 7.00 | 100k shots, b=2000, K=1, t=10 | 22 | 85 |
| 577 | 6.91 | 50k shots, b=2000, K=2, t=7 | 12 | 67 |
| 619 | 6.74 | 50k shots, b=2000, K=4, t=4 | 12 | 55 |
| 688 | 6.02 | 50k shots, b=2000, K=2, t=8 | 12 | 89 |
| 803 | 5.99 | 50k shots, b=2000, K=2, t=9 | 12 | 89 |
| 908 | 5.76 | 100k shots, b=2000, K=2, t=10 | 22 | 102 |
| 1496 | 5.64 | 100k shots, b=2000, K=4, t=8 | 22 | 95 |
| 1668 | 5.61 | 50k shots, b=2000, K=4, t=9 | 12 | 86 |
| 1743 | 5.50 | 100k shots, b=2000, K=4, t=9 | 22 | 100 |
| 1908 | 5.47 | 50k shots, b=2000, K=4, t=10 | 12 | 90 |
| 1980 | 5.05 | 100k shots, b=2000, K=4, t=10 | 22 | 105 |

**N2_2.00: core-seconds Pareto frontier**

| core-s [measured] | error mHa [derived] | configuration | QPU-s [modeled] | peak MB [measured] |
|---|---|---|---|---|
| 8 | 69.56 | 50k shots, b=500, K=1, t=1 | 12 | 12 |
| 9 | 51.37 | 20k shots, b=1000, K=1, t=1 | 6 | 12 |
| 16 | 38.84 | 50k shots, b=2000, K=1, t=1 | 12 | 21 |
| 23 | 37.26 | 100k shots, b=1000, K=1, t=1 | 22 | 24 |
| 28 | 32.45 | 100k shots, b=2000, K=1, t=1 | 22 | 32 |
| 60 | 30.55 | 100k shots, b=2000, K=1, t=2 | 22 | 36 |
| 93 | 28.85 | 100k shots, b=2000, K=1, t=3 | 22 | 38 |
| 128 | 28.09 | 100k shots, b=2000, K=1, t=4 | 22 | 41 |
| 165 | 27.31 | 100k shots, b=2000, K=1, t=5 | 22 | 41 |
| 203 | 27.14 | 100k shots, b=2000, K=1, t=6 | 22 | 41 |
| 238 | 27.14 | 100k shots, b=2000, K=1, t=7 | 22 | 41 |
| 274 | 27.13 | 100k shots, b=2000, K=1, t=8 | 22 | 41 |
| 291 | 26.99 | 100k shots, b=1000, K=1, t=9 | 22 | 37 |
| 310 | 26.60 | 100k shots, b=2000, K=1, t=9 | 22 | 41 |
| 346 | 26.32 | 100k shots, b=2000, K=1, t=10 | 22 | 41 |

Tutorial default settings (100k shots, b=1000, K=2, t=5) for reference: N2_1.00 10.03 mHa / 185 core-s, N2_1.30 10.20 mHa / 236 core-s, N2_2.00 28.15 mHa / 300 core-s.

## 2-3. Three tiers: offline oracle, shared fixed, telemetry-only stopping

| tier | what it uses | implementable? | how it is chosen here |
|---|---|---|---|
| **1. Offline per-geometry oracle** | the exact reference energy of each geometry, and every recorded run | **No.** It needs the answer the job is computing. It is an upper bound on savings, not a scheduler. | cheapest configuration reaching the target, per geometry, in-sample |
| **2. Best shared fixed configuration** | nothing at run time; one setting for every job | Yes | the one (shots, b, K, t) reaching the target on all tuning geometries at the lowest total cost, in-sample; plus leave-one-out (LOO) |
| **3. Shared setting + observable stopping** | only the job's own best energy per iteration (no reference) | Yes | one (shots, b, K, delta) for all jobs, in-sample; a job stops after 2 consecutive iterations each improving by < delta (delta in [0.1, 0.3, 1.0, 3.0] mHa), else at the 10-iteration cap. Replayed on the recorded runs (each prefix is exactly what a live run would produce). |
| P1 adaptive policy (Dev B) | telemetry: string statistics, batch spread, gains, measured cost | Yes | **not measured in this report** |

Tier 3 is a deliberately simple practical floor (it adapts only *when to stop*, not shots, b or K). It is not the P1 policy.

Headroom = 1 - (tier-1 total) / (tier-2 total): the most any policy could save over the best shared fixed setting on these runs. *LOO*: the shared configuration is chosen on the other geometries and applied to the held one, closer to how a fixed setting is used in practice.

Common achievable targets: every geometry reaches 26.32 mHa somewhere in the grid, so targets [30.0, 50.0] mHa are evaluated.

| cost metric | target mHa | tier 2: best shared fixed | tier 2 total | tier 1 total (offline upper bound) | headroom (in-sample) | LOO: tier-2 config chosen on the others, applied to held geometry |
|---|---|---|---|---|---|---|
| core-seconds [measured] | 30.0 | 100k shots, b=2000, K=1, t=3 | 257 | 104 | **60%** | N2_1.00: met (8.0 mHa, 17.22x oracle); N2_1.30: met (9.9 mHa, 13.62x oracle); N2_2.00: MISSED (70.2 mHa, 0.12x oracle) |
| core-seconds [measured] | 50.0 | 50k shots, b=1000, K=1, t=1 | 36 | 25 | **32%** | N2_1.00: met (12.7 mHa, 2.42x oracle); N2_1.30: met (17.3 mHa, 2.18x oracle); N2_2.00: MISSED (52.7 mHa, 0.56x oracle) |
| QPU-seconds [modeled] | 30.0 | 100k shots, b=2000, K=4, t=9 | 66 | 34 | **48%** | N2_1.00: met (7.7 mHa, 3.67x oracle); N2_1.30: met (5.5 mHa, 3.67x oracle); N2_2.00: MISSED (51.4 mHa, 0.27x oracle) |
| QPU-seconds [modeled] | 50.0 | 20k shots, b=500, K=2, t=8 | 18 | 18 | **0%** | N2_1.00: met (15.1 mHa, 1.00x oracle); N2_1.30: met (12.3 mHa, 1.00x oracle); N2_2.00: MISSED (51.4 mHa, 1.00x oracle) |
| time to result, s [measured wall; includes modeled QPU service waited in real time] | 30.0 | 100k shots, b=1000, K=4, t=3 | 251 | 131 | **48%** | N2_1.00: met (11.2 mHa, 6.82x oracle); N2_1.30: met (10.4 mHa, 6.57x oracle); N2_2.00: MISSED (70.2 mHa, 0.17x oracle) |
| time to result, s [measured wall; includes modeled QPU service waited in real time] | 50.0 | 20k shots, b=500, K=4, t=2 | 74 | 48 | **36%** | N2_1.00: met (12.7 mHa, 2.16x oracle); N2_1.30: met (9.0 mHa, 4.84x oracle); N2_2.00: MISSED (70.2 mHa, 0.74x oracle) |
| core-s + 100 x QPU-s [measured + modeled; weight 100 is an assumption] | 30.0 | 100k shots, b=2000, K=1, t=3 | 6857 | 3504 | **49%** | N2_1.00: met (8.0 mHa, 3.76x oracle); N2_1.30: met (9.9 mHa, 3.77x oracle); N2_2.00: MISSED (70.2 mHa, 0.27x oracle) |
| core-s + 100 x QPU-s [measured + modeled; weight 100 is an assumption] | 50.0 | 20k shots, b=1000, K=1, t=2 | 1863 | 1829 | **2%** | N2_1.00: met (15.8 mHa, 1.03x oracle); N2_1.30: met (14.2 mHa, 1.03x oracle); N2_2.00: MISSED (70.2 mHa, 0.99x oracle) |

**Tier comparison.** Tier-3 saving is measured against tier 2 on the same recorded runs. 'Share of headroom' = (tier 2 - tier 3) / (tier 2 - tier 1).

| cost metric | target mHa | tier 2 total | tier 3 total (setting; stop iteration per geometry) | tier 3 saving vs tier 2 | tier 1 total (not implementable) | share of headroom recovered by tier 3 |
|---|---|---|---|---|---|---|
| core-seconds [measured] | 30.0 | 257 | 217 (100k, b=1000, K=1, delta=3.0; stops at t=3/3/4) | 15% | 104 | 26% |
| core-seconds [measured] | 50.0 | 36 | 100 (20k, b=500, K=1, delta=3.0; stops at t=3/4/4) | -174% | 25 | -548% |
| QPU-seconds [modeled] | 30.0 | 66 | 66 (100k, b=500, K=2, delta=0.1; stops at t=10/10/10) | 0% | 34 | 0% |
| QPU-seconds [modeled] | 50.0 | 18 | 18 (20k, b=500, K=4, delta=0.1; stops at t=6/10/7) | 0% | 18 | - |
| time to result, s [measured wall; includes modeled QPU service waited in real time] | 30.0 | 251 | 295 (100k, b=1000, K=1, delta=3.0; stops at t=3/3/4) | -18% | 131 | -37% |
| time to result, s [measured wall; includes modeled QPU service waited in real time] | 50.0 | 74 | 122 (20k, b=500, K=1, delta=3.0; stops at t=3/4/4) | -64% | 48 | -180% |
| core-s + 100 x QPU-s [measured + modeled; weight 100 is an assumption] | 30.0 | 6857 | 6817 (100k, b=1000, K=1, delta=3.0; stops at t=3/3/4) | 1% | 3504 | 1% |
| core-s + 100 x QPU-s [measured + modeled; weight 100 is an assumption] | 50.0 | 1863 | 1900 (20k, b=500, K=1, delta=3.0; stops at t=3/4/4) | -2% | 1829 | -108% |

Tier-1 offline oracle configurations (core-seconds; chosen with the reference energy, so not something a scheduler could pick):

| target mHa | N2_1.00 | N2_1.30 | N2_2.00 |
|---|---|---|---|
| 30.0 | 20k shots, b=500, K=1, t=1 | 20k shots, b=500, K=1, t=1 | 100k shots, b=2000, K=1, t=3 |
| 50.0 | 20k shots, b=500, K=1, t=1 | 100k shots, b=500, K=1, t=1 | 50k shots, b=2000, K=1, t=1 |

## 4. Sample, batch, CPU and memory trade-offs

Error after the last iteration (t = 10) [derived] and core-seconds [measured], by shots x b, one table per K. `-` = run not finished or timed out before t.

**N2_1.00, K=1** (error mHa / core-s)

| shots \ b | 500 | 1000 | 2000 |
|---|---|---|---|
| 20k | 15.50 / 90 | 15.03 / 113 | 15.03 / 90 |
| 50k | 12.06 / 112 | 9.70 / 173 | 9.59 / 196 |
| 100k | 10.46 / 108 | 8.21 / 204 | 7.70 / 283 |

**N2_1.00, K=2** (error mHa / core-s)

| shots \ b | 500 | 1000 | 2000 |
|---|---|---|---|
| 20k | 15.05 / 216 | 15.03 / 171 | 15.03 / 144 |
| 50k | 10.57 / 268 | 9.71 / 396 | 9.59 / 488 |
| 100k | 9.73 / 266 | 8.52 / 442 | 7.61 / 504 |

**N2_1.00, K=4** (error mHa / core-s)

| shots \ b | 500 | 1000 | 2000 |
|---|---|---|---|
| 20k | 15.05 / 441 | 15.03 / 581 | 15.03 / 514 |
| 50k | 10.19 / 559 | 9.64 / 793 | 9.59 / 1068 |
| 100k | 9.37 / 580 | 7.92 / 814 | 7.62 / 1371 |

**N2_1.30, K=1** (error mHa / core-s)

| shots \ b | 500 | 1000 | 2000 |
|---|---|---|---|
| 20k | 12.31 / 134 | 10.55 / 218 | 8.54 / 243 |
| 50k | 11.46 / 143 | 8.96 / 240 | 7.29 / 377 |
| 100k | 11.69 / 137 | 9.18 / 297 | 7.00 / 419 |

**N2_1.30, K=2** (error mHa / core-s)

| shots \ b | 500 | 1000 | 2000 |
|---|---|---|---|
| 20k | 11.81 / 291 | 10.11 / 500 | 7.64 / 742 |
| 50k | 10.52 / 316 | 9.49 / 572 | 5.90 / 914 |
| 100k | 11.10 / 315 | 9.03 / 626 | 5.76 / 908 |

**N2_1.30, K=4** (error mHa / core-s)

| shots \ b | 500 | 1000 | 2000 |
|---|---|---|---|
| 20k | 11.52 / 633 | 9.03 / 1099 | 8.55 / 1580 |
| 50k | 8.53 / 699 | 7.39 / 1190 | 5.47 / 1908 |
| 100k | 10.63 / 773 | 7.77 / 1260 | 5.05 / 1980 |

**N2_2.00, K=1** (error mHa / core-s)

| shots \ b | 500 | 1000 | 2000 |
|---|---|---|---|
| 20k | 45.50 / 121 | 46.27 / 98 | 46.27 / 110 |
| 50k | 36.39 / 154 | 33.87 / 211 | 33.87 / 213 |
| 100k | 31.98 / 190 | 26.98 / 325 | 26.32 / 346 |

**N2_2.00, K=2** (error mHa / core-s)

| shots \ b | 500 | 1000 | 2000 |
|---|---|---|---|
| 20k | 45.72 / 248 | 46.27 / 250 | 46.27 / 157 |
| 50k | 38.48 / 376 | 33.87 / 517 | 33.87 / 511 |
| 100k | 29.88 / 378 | 26.81 / 664 | 26.32 / 770 |

**N2_2.00, K=4** (error mHa / core-s)

| shots \ b | 500 | 1000 | 2000 |
|---|---|---|---|
| 20k | 43.68 / 532 | 46.27 / 547 | 46.27 / 552 |
| 50k | 35.35 / 767 | 33.87 / 1029 | 33.87 / 1084 |
| 100k | 28.61 / 1025 | 26.74 / 1473 | 26.32 / 1669 |

Per-iteration cost by b and K, averaged over geometries, shots and iterations:

| b | K | wall per iteration s [measured] | core-s per iteration [measured] | mean max subspace dim | max peak memory MB [measured] |
|---|---|---|---|---|---|
| 500 | 1 | 13.8 | 10.4 | 74,455 | 34 |
| 500 | 2 | 15.6 | 23.5 | 76,764 | 32 |
| 500 | 4 | 17.7 | 52.0 | 80,402 | 33 |
| 1000 | 1 | 21.5 | 17.6 | 128,412 | 59 |
| 1000 | 2 | 23.8 | 38.4 | 128,409 | 52 |
| 1000 | 4 | 25.4 | 80.3 | 131,836 | 69 |
| 2000 | 1 | 25.9 | 22.5 | 181,051 | 85 |
| 2000 | 2 | 29.3 | 49.9 | 184,339 | 102 |
| 2000 | 4 | 33.6 | 113.7 | 183,319 | 105 |

Peak memory over the whole grid: **105 MB** per solve [measured], against a 5000 MB budget.

## 5. Failed and timed-out configurations

Timed out (cap 1200 s per run; finished iterations are kept and used above): 0.

Failed: 0.

Not run yet: 0.

## 6. Is there a plateau after iteration 5?

Per run: improvement from iteration 1 to the last one, how much of it comes after iteration 5, the iteration t90 by which 90% of it was reached, and the largest single-iteration improvement after iteration 5. Iteration-to-iteration differences are observable (the reference is a constant), so an online rule could see them. The window is 10 iterations; nothing beyond is known. Per-run data: `plateau.csv`.

**By geometry**

| geometry | runs | median share of gain after t=5 | range | median gain after t=5, mHa | max gain after t=5, mHa | median t90 | runs with a step > 1 mHa after t=5 |
|---|---|---|---|---|---|---|---|
| N2_1.00 | 27 | 16% | 6% - 40% | 0.40 | 2.53 | 6 | 2 |
| N2_1.30 | 27 | 17% | 6% - 44% | 1.78 | 3.15 | 7 | 4 |
| N2_2.00 | 27 | 16% | 8% - 38% | 1.76 | 5.22 | 7 | 6 |

**By shots**

| shots | runs | median share of gain after t=5 | range | median gain after t=5, mHa | max gain after t=5, mHa | median t90 | runs with a step > 1 mHa after t=5 |
|---|---|---|---|---|---|---|---|
| 20000 | 27 | 13% | 6% - 38% | 0.79 | 3.15 | 7 | 2 |
| 50000 | 27 | 16% | 6% - 44% | 1.33 | 4.00 | 6 | 3 |
| 100000 | 27 | 17% | 8% - 40% | 1.74 | 5.22 | 7 | 7 |

**By samples per batch b**

| samples per batch b | runs | median share of gain after t=5 | range | median gain after t=5, mHa | max gain after t=5, mHa | median t90 | runs with a step > 1 mHa after t=5 |
|---|---|---|---|---|---|---|---|
| 500 | 27 | 16% | 6% - 40% | 2.16 | 5.22 | 7 | 8 |
| 1000 | 27 | 17% | 6% - 38% | 1.13 | 2.39 | 7 | 1 |
| 2000 | 27 | 16% | 6% - 44% | 0.45 | 2.34 | 7 | 3 |

**By batches K**

| batches K | runs | median share of gain after t=5 | range | median gain after t=5, mHa | max gain after t=5, mHa | median t90 | runs with a step > 1 mHa after t=5 |
|---|---|---|---|---|---|---|---|
| 1 | 27 | 16% | 6% - 40% | 1.44 | 5.22 | 6 | 8 |
| 2 | 27 | 17% | 6% - 44% | 1.38 | 3.86 | 7 | 3 |
| 4 | 27 | 16% | 6% - 38% | 1.09 | 3.66 | 7 | 1 |

## 7. Sensitivity to sampling, batches and iteration count

Main effect of a factor = spread (max - min) of the mean error across its levels, averaging over the other factors, at the last iteration all finished runs share. On a partial grid the levels may be unbalanced. Iteration effect = median improvement from t=1 to that iteration. [derived]

| geometry | runs | at t | shots effect mHa (best level) | b effect mHa (best) | K effect mHa (best) | iteration effect mHa (median) | best / worst error mHa |
|---|---|---|---|---|---|---|---|
| N2_1.00 | 27 | 10 | 6.51 (100000) | 1.24 (2000) | 0.43 (4) | 3.01 | 7.61 / 15.50 |
| N2_1.30 | 27 | 10 | 1.67 (50000) | 4.26 (2000) | 1.45 (4) | 6.78 | 5.05 / 12.31 |
| N2_2.00 | 27 | 10 | 18.06 (100000) | 1.80 (2000) | 0.72 (4) | 6.12 | 26.32 / 46.27 |

## 8. Why the observable stopping rule does poorly, and candidate signals

Remaining gain = (best energy where the rule stops) - (best energy at the last recorded iteration), a difference of the job's own energies, so it needs no reference. 'Premature' = more than 1 mHa still to come within the recorded window. [derived, replayed]

| delta mHa | runs | rule fired | median stop t | median remaining mHa | max remaining mHa | premature (> 1 mHa left) |
|---|---|---|---|---|---|---|
| 0.1 | 81 | 31 | 10 | 0.00 | 0.81 | 0 |
| 0.3 | 81 | 64 | 8 | 0.07 | 2.34 | 3 |
| 1.0 | 81 | 81 | 5 | 0.99 | 3.57 | 40 |
| 3.0 | 81 | 81 | 3 | 2.12 | 5.22 | 62 |

Candidate observable signals at iteration t, scored against the remaining gain. Spearman rho > 0 and AUC > 0.5 mean the signal is larger when more improvement is still to come (AUC for 'more than 1 mHa still to come'). Points from the same run are not independent, so treat these as descriptive, not as significance tests. The pooled rho is inflated because remaining gain falls with t by construction; the within-t rho removes that. `batch_spread` exists only for K > 1.

| signal | points | runs | Spearman rho (pooled) | rho within same t (median over t) | AUC (> 1 mHa left) | points with > 1 mHa left |
|---|---|---|---|---|---|---|
| last_gain_mha | 567 | 81 | 0.78 | 0.68 (7 t) | 0.89 | 290 |
| dim_growth | 567 | 81 | 0.75 | 0.61 (7 t) | 0.88 | 290 |
| batch_spread_mha | 378 | 54 | 0.53 | 0.57 (7 t) | 0.76 | 191 |
| predicted_remaining_mha | 567 | 81 | -0.04 | 0.41 (6 t) | 0.51 | 290 |

## Limits: what these numbers do not show

- **One seed per configuration.** The oracle picks the cheapest configuration that reached the target with this seed; part of its advantage can be luck (winner's curse), which inflates headroom. Seed variation has not been measured.
- **In-sample.** Oracle and shared fixed are both chosen on these 3 tuning geometries. Held-out geometries were not run. The LOO column is the only out-of-sample check, and it uses 2 geometries to pick a setting.
- **Tier 1 is not a scheduler.** It picks settings with the exact answer in hand, so it bounds what any policy could save; an online policy must find settings from telemetry and pays for exploring. Reaching a fraction of this headroom is the realistic aim.
- **Grid only.** Settings between grid points, shots added between iterations, threads > 1 per batch and max_dim caps were not run.
- **Single job.** No contention between jobs; multi-tenant effects are not measured here.
- QPU time is modeled (2 s overhead + 0.2 ms/shot), not hardware time. The weight 100 in the combined metric is an assumption.
