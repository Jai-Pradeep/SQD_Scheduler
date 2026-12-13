# Headroom analysis: grid_v1 (PRELIMINARY)

Generated 2026-12-13 12:04 by `python -m qcs.eval.headroom`. Grid code commit `473d198` on `feat/runtime-error-cost`.

**Runs finished: 54/81.** Problem `n2_631g_fc` (16 orbitals). Single job per run, run sequentially, 4 cores available, 1 thread per batch, job seed [11] for every configuration.

Labels: **[measured]** classical wall clock, core-seconds, memory; **[modeled]** QPU time; **[derived]** errors vs exact (FCI) reference, frontiers, headroom. Nothing below is extrapolated; the *Limits* section lists what these numbers do not show.

| geometry | (shots, b, K) runs finished | configurations incl. t |
|---|---|---|
| N2_1.00 | 18 | 180 |
| N2_1.30 | 18 | 180 |
| N2_2.00 | 18 | 180 |

## 1. Error vs cost per geometry

Figure: `fig1_error_vs_core_seconds.png` (every configuration in gray, Pareto frontier in color) and `fig2_frontiers_by_metric.png` (frontiers for core-seconds, QPU-seconds, time to result). Full data: `curves.csv` (one row per configuration).

| geometry | lowest error mHa [derived] | at | core-s [measured] | QPU-s [modeled] | # configs within 1.6 mHa |
|---|---|---|---|---|---|
| N2_1.00 | 7.92 | 100k shots, b=1000, K=4, t=10 | 814 | 22 | 0 |
| N2_1.30 | 7.39 | 50k shots, b=1000, K=4, t=10 | 1190 | 12 | 0 |
| N2_2.00 | 26.74 | 100k shots, b=1000, K=4, t=10 | 1473 | 22 | 0 |

**N2_1.00: core-seconds Pareto frontier**

| core-s [measured] | error mHa [derived] | configuration | QPU-s [modeled] | peak MB [measured] |
|---|---|---|---|---|
| 4 | 20.28 | 20k shots, b=500, K=1, t=1 | 6 | 11 |
| 5 | 17.78 | 50k shots, b=500, K=1, t=1 | 12 | 12 |
| 5 | 16.78 | 100k shots, b=500, K=1, t=1 | 22 | 13 |
| 9 | 15.85 | 20k shots, b=1000, K=1, t=1 | 6 | 23 |
| 11 | 12.73 | 50k shots, b=1000, K=1, t=1 | 12 | 26 |
| 25 | 11.42 | 50k shots, b=1000, K=1, t=2 | 12 | 34 |
| 41 | 11.22 | 50k shots, b=1000, K=1, t=3 | 12 | 38 |
| 58 | 10.49 | 50k shots, b=1000, K=1, t=4 | 12 | 40 |
| 75 | 10.13 | 50k shots, b=1000, K=1, t=5 | 12 | 40 |
| 84 | 9.35 | 100k shots, b=1000, K=1, t=5 | 22 | 44 |
| 106 | 8.81 | 100k shots, b=1000, K=1, t=6 | 22 | 44 |
| 130 | 8.51 | 100k shots, b=1000, K=1, t=7 | 22 | 44 |
| 154 | 8.32 | 100k shots, b=1000, K=1, t=8 | 22 | 46 |
| 178 | 8.30 | 100k shots, b=1000, K=1, t=9 | 22 | 46 |
| 204 | 8.21 | 100k shots, b=1000, K=1, t=10 | 22 | 48 |
| 565 | 8.21 | 100k shots, b=1000, K=4, t=8 | 22 | 41 |
| 685 | 8.00 | 100k shots, b=1000, K=4, t=9 | 22 | 46 |
| 814 | 7.92 | 100k shots, b=1000, K=4, t=10 | 22 | 49 |

**N2_1.30: core-seconds Pareto frontier**

| core-s [measured] | error mHa [derived] | configuration | QPU-s [modeled] | peak MB [measured] |
|---|---|---|---|---|
| 4 | 30.52 | 100k shots, b=500, K=1, t=1 | 22 | 11 |
| 6 | 24.32 | 20k shots, b=500, K=1, t=1 | 6 | 12 |
| 9 | 17.33 | 50k shots, b=1000, K=1, t=1 | 12 | 21 |
| 10 | 16.41 | 20k shots, b=1000, K=1, t=1 | 6 | 24 |
| 13 | 15.81 | 100k shots, b=1000, K=1, t=1 | 22 | 26 |
| 24 | 13.41 | 50k shots, b=1000, K=1, t=2 | 12 | 32 |
| 32 | 12.97 | 100k shots, b=1000, K=1, t=2 | 22 | 37 |
| 42 | 12.17 | 50k shots, b=1000, K=1, t=3 | 12 | 40 |
| 55 | 11.73 | 100k shots, b=1000, K=1, t=3 | 22 | 46 |
| 62 | 11.66 | 50k shots, b=1000, K=1, t=4 | 12 | 45 |
| 83 | 11.10 | 100k shots, b=1000, K=1, t=4 | 22 | 52 |
| 113 | 10.79 | 50k shots, b=1000, K=1, t=6 | 12 | 47 |
| 140 | 10.73 | 20k shots, b=1000, K=1, t=7 | 6 | 45 |
| 142 | 10.03 | 50k shots, b=1000, K=1, t=7 | 12 | 54 |
| 172 | 9.44 | 50k shots, b=1000, K=1, t=8 | 12 | 59 |
| 206 | 9.32 | 50k shots, b=1000, K=1, t=9 | 12 | 59 |
| 219 | 9.30 | 100k shots, b=1000, K=1, t=8 | 22 | 57 |
| 240 | 8.96 | 50k shots, b=1000, K=1, t=10 | 12 | 59 |
| 574 | 8.38 | 50k shots, b=1000, K=4, t=6 | 12 | 42 |
| 720 | 8.02 | 50k shots, b=1000, K=4, t=7 | 12 | 42 |
| 871 | 7.87 | 50k shots, b=1000, K=4, t=8 | 12 | 42 |
| 1028 | 7.51 | 50k shots, b=1000, K=4, t=9 | 12 | 62 |
| 1190 | 7.39 | 50k shots, b=1000, K=4, t=10 | 12 | 69 |

**N2_2.00: core-seconds Pareto frontier**

| core-s [measured] | error mHa [derived] | configuration | QPU-s [modeled] | peak MB [measured] |
|---|---|---|---|---|
| 8 | 69.56 | 50k shots, b=500, K=1, t=1 | 12 | 12 |
| 9 | 51.37 | 20k shots, b=1000, K=1, t=1 | 6 | 12 |
| 16 | 38.84 | 50k shots, b=1000, K=1, t=1 | 12 | 22 |
| 23 | 37.26 | 100k shots, b=1000, K=1, t=1 | 22 | 24 |
| 35 | 36.47 | 50k shots, b=1000, K=1, t=2 | 12 | 24 |
| 51 | 33.85 | 100k shots, b=1000, K=1, t=2 | 22 | 31 |
| 82 | 31.84 | 100k shots, b=1000, K=1, t=3 | 22 | 34 |
| 117 | 29.50 | 100k shots, b=1000, K=1, t=4 | 22 | 37 |
| 154 | 28.94 | 100k shots, b=1000, K=1, t=5 | 22 | 37 |
| 191 | 27.74 | 100k shots, b=1000, K=1, t=6 | 22 | 37 |
| 225 | 27.49 | 100k shots, b=1000, K=1, t=7 | 22 | 37 |
| 257 | 27.39 | 100k shots, b=1000, K=1, t=8 | 22 | 37 |
| 291 | 26.99 | 100k shots, b=1000, K=1, t=9 | 22 | 37 |
| 325 | 26.98 | 100k shots, b=1000, K=1, t=10 | 22 | 37 |
| 664 | 26.81 | 100k shots, b=1000, K=2, t=10 | 22 | 31 |
| 1296 | 26.79 | 100k shots, b=1000, K=4, t=9 | 22 | 25 |
| 1473 | 26.74 | 100k shots, b=1000, K=4, t=10 | 22 | 25 |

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

Common achievable targets: every geometry reaches 26.74 mHa somewhere in the grid, so targets [30.0, 50.0] mHa are evaluated.

| cost metric | target mHa | tier 2: best shared fixed | tier 2 total | tier 1 total (offline upper bound) | headroom (in-sample) | LOO: tier-2 config chosen on the others, applied to held geometry |
|---|---|---|---|---|---|---|
| core-seconds [measured] | 30.0 | 100k shots, b=1000, K=1, t=4 | 264 | 128 | **51%** | N2_1.00: met (11.2 mHa, 14.67x oracle); N2_1.30: met (11.1 mHa, 12.76x oracle); N2_2.00: MISSED (70.2 mHa, 0.10x oracle) |
| core-seconds [measured] | 50.0 | 50k shots, b=1000, K=1, t=1 | 36 | 25 | **31%** | N2_1.00: met (12.7 mHa, 2.42x oracle); N2_1.30: met (17.3 mHa, 2.18x oracle); N2_2.00: MISSED (52.7 mHa, 0.55x oracle) |
| QPU-seconds [modeled] | 30.0 | 100k shots, b=1000, K=2, t=9 | 66 | 34 | **48%** | N2_1.00: met (8.6 mHa, 3.67x oracle); N2_1.30: met (9.2 mHa, 3.67x oracle); N2_2.00: MISSED (51.4 mHa, 0.27x oracle) |
| QPU-seconds [modeled] | 50.0 | 20k shots, b=500, K=2, t=8 | 18 | 18 | **0%** | N2_1.00: met (15.1 mHa, 1.00x oracle); N2_1.30: met (12.3 mHa, 1.00x oracle); N2_2.00: MISSED (51.4 mHa, 1.00x oracle) |
| time to result, s [measured wall; includes modeled QPU service waited in real time] | 30.0 | 100k shots, b=1000, K=4, t=3 | 251 | 131 | **48%** | N2_1.00: met (11.2 mHa, 6.82x oracle); N2_1.30: met (10.4 mHa, 6.57x oracle); N2_2.00: MISSED (70.2 mHa, 0.17x oracle) |
| time to result, s [measured wall; includes modeled QPU service waited in real time] | 50.0 | 20k shots, b=500, K=4, t=2 | 74 | 48 | **36%** | N2_1.00: met (12.7 mHa, 2.16x oracle); N2_1.30: met (13.3 mHa, 3.20x oracle); N2_2.00: MISSED (70.2 mHa, 0.74x oracle) |
| core-s + 100 x QPU-s [measured + modeled; weight 100 is an assumption] | 30.0 | 100k shots, b=1000, K=1, t=4 | 6864 | 3528 | **49%** | N2_1.00: met (11.2 mHa, 3.75x oracle); N2_1.30: met (11.1 mHa, 3.76x oracle); N2_2.00: MISSED (70.2 mHa, 0.26x oracle) |
| core-s + 100 x QPU-s [measured + modeled; weight 100 is an assumption] | 50.0 | 20k shots, b=1000, K=1, t=2 | 1863 | 1829 | **2%** | N2_1.00: met (15.8 mHa, 1.03x oracle); N2_1.30: met (14.2 mHa, 1.03x oracle); N2_2.00: MISSED (70.2 mHa, 0.99x oracle) |

**Tier comparison.** Tier-3 saving is measured against tier 2 on the same recorded runs. 'Share of headroom' = (tier 2 - tier 3) / (tier 2 - tier 1).

| cost metric | target mHa | tier 2 total | tier 3 total (setting; stop iteration per geometry) | tier 3 saving vs tier 2 | tier 1 total (not implementable) | share of headroom recovered by tier 3 |
|---|---|---|---|---|---|---|
| core-seconds [measured] | 30.0 | 264 | 217 (100k, b=1000, K=1, delta=3.0; stops at t=3/3/4) | 18% | 128 | 35% |
| core-seconds [measured] | 50.0 | 36 | 100 (20k, b=500, K=1, delta=3.0; stops at t=3/4/4) | -174% | 25 | -561% |
| QPU-seconds [modeled] | 30.0 | 66 | 66 (100k, b=500, K=2, delta=0.1; stops at t=10/10/10) | 0% | 34 | 0% |
| QPU-seconds [modeled] | 50.0 | 18 | 18 (20k, b=500, K=4, delta=0.1; stops at t=6/10/7) | 0% | 18 | - |
| time to result, s [measured wall; includes modeled QPU service waited in real time] | 30.0 | 251 | 295 (100k, b=1000, K=1, delta=3.0; stops at t=3/3/4) | -18% | 131 | -37% |
| time to result, s [measured wall; includes modeled QPU service waited in real time] | 50.0 | 74 | 122 (20k, b=500, K=1, delta=3.0; stops at t=3/4/4) | -64% | 48 | -180% |
| core-s + 100 x QPU-s [measured + modeled; weight 100 is an assumption] | 30.0 | 6864 | 6817 (100k, b=1000, K=1, delta=3.0; stops at t=3/3/4) | 1% | 3528 | 1% |
| core-s + 100 x QPU-s [measured + modeled; weight 100 is an assumption] | 50.0 | 1863 | 1900 (20k, b=500, K=1, delta=3.0; stops at t=3/4/4) | -2% | 1829 | -108% |

Tier-1 offline oracle configurations (core-seconds; chosen with the reference energy, so not something a scheduler could pick):

| target mHa | N2_1.00 | N2_1.30 | N2_2.00 |
|---|---|---|---|
| 30.0 | 20k shots, b=500, K=1, t=1 | 20k shots, b=500, K=1, t=1 | 100k shots, b=1000, K=1, t=4 |
| 50.0 | 20k shots, b=500, K=1, t=1 | 100k shots, b=500, K=1, t=1 | 50k shots, b=1000, K=1, t=1 |

## 4. Sample, batch, CPU and memory trade-offs

Error after the last iteration (t = 10) [derived] and core-seconds [measured], by shots x b, one table per K. `-` = run not finished or timed out before t.

**N2_1.00, K=1** (error mHa / core-s)

| shots \ b | 500 | 1000 |
|---|---|---|
| 20k | 15.50 / 90 | 15.03 / 113 |
| 50k | 12.06 / 112 | 9.70 / 173 |
| 100k | 10.46 / 108 | 8.21 / 204 |

**N2_1.00, K=2** (error mHa / core-s)

| shots \ b | 500 | 1000 |
|---|---|---|
| 20k | 15.05 / 216 | 15.03 / 171 |
| 50k | 10.57 / 268 | 9.71 / 396 |
| 100k | 9.73 / 266 | 8.52 / 442 |

**N2_1.00, K=4** (error mHa / core-s)

| shots \ b | 500 | 1000 |
|---|---|---|
| 20k | 15.05 / 441 | 15.03 / 581 |
| 50k | 10.19 / 559 | 9.64 / 793 |
| 100k | 9.37 / 580 | 7.92 / 814 |

**N2_1.30, K=1** (error mHa / core-s)

| shots \ b | 500 | 1000 |
|---|---|---|
| 20k | 12.31 / 134 | 10.55 / 218 |
| 50k | 11.46 / 143 | 8.96 / 240 |
| 100k | 11.69 / 137 | 9.18 / 297 |

**N2_1.30, K=2** (error mHa / core-s)

| shots \ b | 500 | 1000 |
|---|---|---|
| 20k | 11.81 / 291 | 10.11 / 500 |
| 50k | 10.52 / 316 | 9.49 / 572 |
| 100k | 11.10 / 315 | 9.03 / 626 |

**N2_1.30, K=4** (error mHa / core-s)

| shots \ b | 500 | 1000 |
|---|---|---|
| 20k | 11.52 / 633 | 9.03 / 1099 |
| 50k | 8.53 / 699 | 7.39 / 1190 |
| 100k | 10.63 / 773 | 7.77 / 1260 |

**N2_2.00, K=1** (error mHa / core-s)

| shots \ b | 500 | 1000 |
|---|---|---|
| 20k | 45.50 / 121 | 46.27 / 98 |
| 50k | 36.39 / 154 | 33.87 / 211 |
| 100k | 31.98 / 190 | 26.98 / 325 |

**N2_2.00, K=2** (error mHa / core-s)

| shots \ b | 500 | 1000 |
|---|---|---|
| 20k | 45.72 / 248 | 46.27 / 250 |
| 50k | 38.48 / 376 | 33.87 / 517 |
| 100k | 29.88 / 378 | 26.81 / 664 |

**N2_2.00, K=4** (error mHa / core-s)

| shots \ b | 500 | 1000 |
|---|---|---|
| 20k | 43.68 / 532 | 46.27 / 547 |
| 50k | 35.35 / 767 | 33.87 / 1029 |
| 100k | 28.61 / 1025 | 26.74 / 1473 |

Per-iteration cost by b and K, averaged over geometries, shots and iterations:

| b | K | wall per iteration s [measured] | core-s per iteration [measured] | mean max subspace dim | max peak memory MB [measured] |
|---|---|---|---|---|---|
| 500 | 1 | 13.8 | 10.4 | 74,455 | 34 |
| 500 | 2 | 15.6 | 23.5 | 76,764 | 32 |
| 500 | 4 | 17.7 | 52.0 | 80,402 | 33 |
| 1000 | 1 | 21.5 | 17.6 | 128,412 | 59 |
| 1000 | 2 | 23.8 | 38.4 | 128,409 | 52 |
| 1000 | 4 | 25.4 | 80.3 | 131,836 | 69 |

Peak memory over the whole grid: **69 MB** per solve [measured], against a 5000 MB budget.

## 5. Failed and timed-out configurations

Timed out (cap 1200 s per run; finished iterations are kept and used above): 0.

Failed: 0.

Not run yet: 27.

## 6. Is there a plateau after iteration 5?

Per run: improvement from iteration 1 to the last one, how much of it comes after iteration 5, the iteration t90 by which 90% of it was reached, and the largest single-iteration improvement after iteration 5. Iteration-to-iteration differences are observable (the reference is a constant), so an online rule could see them. The window is 10 iterations; nothing beyond is known. Per-run data: `plateau.csv`.

**By geometry**

| geometry | runs | median share of gain after t=5 | range | median gain after t=5, mHa | max gain after t=5, mHa | median t90 | runs with a step > 1 mHa after t=5 |
|---|---|---|---|---|---|---|---|
| N2_1.00 | 18 | 17% | 6% - 40% | 0.84 | 2.53 | 7 | 2 |
| N2_1.30 | 18 | 16% | 6% - 29% | 1.79 | 3.15 | 7 | 1 |
| N2_2.00 | 18 | 15% | 8% - 38% | 1.91 | 5.22 | 6 | 6 |

**By shots**

| shots | runs | median share of gain after t=5 | range | median gain after t=5, mHa | max gain after t=5, mHa | median t90 | runs with a step > 1 mHa after t=5 |
|---|---|---|---|---|---|---|---|
| 20000 | 18 | 15% | 6% - 38% | 1.07 | 3.15 | 7 | 2 |
| 50000 | 18 | 14% | 6% - 29% | 1.48 | 4.00 | 7 | 1 |
| 100000 | 18 | 18% | 10% - 40% | 1.88 | 5.22 | 7 | 6 |

**By samples per batch b**

| samples per batch b | runs | median share of gain after t=5 | range | median gain after t=5, mHa | max gain after t=5, mHa | median t90 | runs with a step > 1 mHa after t=5 |
|---|---|---|---|---|---|---|---|
| 500 | 27 | 16% | 6% - 40% | 2.16 | 5.22 | 7 | 8 |
| 1000 | 27 | 17% | 6% - 38% | 1.13 | 2.39 | 7 | 1 |

**By batches K**

| batches K | runs | median share of gain after t=5 | range | median gain after t=5, mHa | max gain after t=5, mHa | median t90 | runs with a step > 1 mHa after t=5 |
|---|---|---|---|---|---|---|---|
| 1 | 18 | 17% | 6% - 40% | 1.77 | 5.22 | 6 | 6 |
| 2 | 18 | 17% | 6% - 38% | 1.51 | 3.86 | 7 | 2 |
| 4 | 18 | 16% | 6% - 38% | 1.62 | 3.66 | 7 | 1 |

## 7. Sensitivity to sampling, batches and iteration count

Main effect of a factor = spread (max - min) of the mean error across its levels, averaging over the other factors, at the last iteration all finished runs share. On a partial grid the levels may be unbalanced. Iteration effect = median improvement from t=1 to that iteration. [derived]

| geometry | runs | at t | shots effect mHa (best level) | b effect mHa (best) | K effect mHa (best) | iteration effect mHa (median) | best / worst error mHa |
|---|---|---|---|---|---|---|---|
| N2_1.00 | 18 | 10 | 6.08 (100000) | 1.02 (1000) | 0.63 (4) | 4.81 | 7.92 / 15.50 |
| N2_1.30 | 18 | 10 | 1.50 (50000) | 2.01 (1000) | 1.55 (4) | 10.19 | 7.39 / 12.31 |
| N2_2.00 | 18 | 10 | 17.12 (100000) | 1.62 (1000) | 1.08 (4) | 10.12 | 26.74 / 46.27 |

## 8. Why the observable stopping rule does poorly, and candidate signals

Remaining gain = (best energy where the rule stops) - (best energy at the last recorded iteration), a difference of the job's own energies, so it needs no reference. 'Premature' = more than 1 mHa still to come within the recorded window. [derived, replayed]

| delta mHa | runs | rule fired | median stop t | median remaining mHa | max remaining mHa | premature (> 1 mHa left) |
|---|---|---|---|---|---|---|
| 0.1 | 54 | 14 | 10 | 0.00 | 0.58 | 0 |
| 0.3 | 54 | 39 | 10 | 0.02 | 0.89 | 0 |
| 1.0 | 54 | 54 | 5 | 1.17 | 3.57 | 31 |
| 3.0 | 54 | 54 | 4 | 2.33 | 5.22 | 47 |

Candidate observable signals at iteration t, scored against the remaining gain. Spearman rho > 0 and AUC > 0.5 mean the signal is larger when more improvement is still to come (AUC for 'more than 1 mHa still to come'). Points from the same run are not independent, so treat these as descriptive, not as significance tests. The pooled rho is inflated because remaining gain falls with t by construction; the within-t rho removes that. `batch_spread` exists only for K > 1.

| signal | points | runs | Spearman rho (pooled) | rho within same t (median over t) | AUC (> 1 mHa left) | points with > 1 mHa left |
|---|---|---|---|---|---|---|
| last_gain_mha | 378 | 54 | 0.80 | 0.64 (7 t) | 0.89 | 223 |
| dim_growth | 378 | 54 | 0.75 | 0.48 (7 t) | 0.88 | 223 |
| batch_spread_mha | 252 | 36 | 0.60 | 0.62 (7 t) | 0.78 | 145 |
| predicted_remaining_mha | 378 | 54 | -0.10 | 0.34 (6 t) | 0.48 | 223 |

## Limits: what these numbers do not show

- **One seed per configuration.** The oracle picks the cheapest configuration that reached the target with this seed; part of its advantage can be luck (winner's curse), which inflates headroom. Seed variation has not been measured.
- **In-sample.** Oracle and shared fixed are both chosen on these 3 tuning geometries. Held-out geometries were not run. The LOO column is the only out-of-sample check, and it uses 2 geometries to pick a setting.
- **Tier 1 is not a scheduler.** It picks settings with the exact answer in hand, so it bounds what any policy could save; an online policy must find settings from telemetry and pays for exploring. Reaching a fraction of this headroom is the realistic aim.
- **Grid only.** Settings between grid points, shots added between iterations, threads > 1 per batch and max_dim caps were not run.
- **Single job.** No contention between jobs; multi-tenant effects are not measured here.
- QPU time is modeled (2 s overhead + 0.2 ms/shot), not hardware time. The weight 100 in the combined metric is an assumption.
