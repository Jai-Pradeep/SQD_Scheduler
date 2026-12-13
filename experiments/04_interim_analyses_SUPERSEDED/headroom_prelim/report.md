# Headroom analysis: grid_v1 (PRELIMINARY)

Generated 2026-12-12 22:39 by `python -m qcs.eval.headroom`. Grid code commit `473d198` on `feat/runtime-error-cost`.

**Runs finished: 17/81.** Problem `n2_631g_fc` (16 orbitals). Single job per run, run sequentially, 4 cores available, 1 thread per batch, job seed [11] for every configuration.

Labels: **[measured]** classical wall clock, core-seconds, memory; **[modeled]** QPU time; **[derived]** errors vs exact (FCI) reference, frontiers, headroom. Nothing below is extrapolated; the *Limits* section lists what these numbers do not show.

| geometry | (shots, b, K) runs finished | configurations incl. t |
|---|---|---|
| N2_1.00 | 6 | 60 |
| N2_1.30 | 6 | 60 |
| N2_2.00 | 5 | 50 |

## 1. Error vs cost per geometry

Figure: `fig1_error_vs_core_seconds.png` (every configuration in gray, Pareto frontier in color) and `fig2_frontiers_by_metric.png` (frontiers for core-seconds, QPU-seconds, time to result). Full data: `curves.csv` (one row per configuration).

| geometry | lowest error mHa [derived] | at | core-s [measured] | QPU-s [modeled] | # configs within 1.6 mHa |
|---|---|---|---|---|---|
| N2_1.00 | 10.19 | 50k shots, b=500, K=4, t=10 | 559 | 12 | 0 |
| N2_1.30 | 8.53 | 50k shots, b=500, K=4, t=10 | 699 | 12 | 0 |
| N2_2.00 | 36.39 | 50k shots, b=500, K=1, t=10 | 154 | 12 | 0 |

**N2_1.00: core-seconds Pareto frontier**

| core-s [measured] | error mHa [derived] | configuration | QPU-s [modeled] | peak MB [measured] |
|---|---|---|---|---|
| 4 | 20.28 | 20k shots, b=500, K=1, t=1 | 6 | 11 |
| 5 | 17.78 | 50k shots, b=500, K=1, t=1 | 12 | 12 |
| 11 | 17.77 | 20k shots, b=500, K=1, t=2 | 6 | 17 |
| 13 | 15.33 | 50k shots, b=500, K=1, t=2 | 12 | 18 |
| 22 | 14.71 | 50k shots, b=500, K=1, t=3 | 12 | 23 |
| 30 | 14.66 | 50k shots, b=500, K=2, t=2 | 12 | 19 |
| 32 | 14.23 | 50k shots, b=500, K=1, t=4 | 12 | 25 |
| 44 | 13.50 | 50k shots, b=500, K=1, t=5 | 12 | 25 |
| 57 | 13.36 | 50k shots, b=500, K=1, t=6 | 12 | 25 |
| 70 | 13.02 | 50k shots, b=500, K=1, t=7 | 12 | 25 |
| 78 | 12.47 | 50k shots, b=500, K=2, t=4 | 12 | 19 |
| 106 | 12.08 | 50k shots, b=500, K=2, t=5 | 12 | 22 |
| 112 | 12.06 | 50k shots, b=500, K=1, t=10 | 12 | 25 |
| 137 | 11.42 | 50k shots, b=500, K=2, t=6 | 12 | 24 |
| 165 | 11.29 | 50k shots, b=500, K=2, t=7 | 12 | 24 |
| 198 | 11.16 | 50k shots, b=500, K=2, t=8 | 12 | 25 |
| 232 | 10.85 | 50k shots, b=500, K=2, t=9 | 12 | 25 |
| 268 | 10.57 | 50k shots, b=500, K=2, t=10 | 12 | 26 |
| 484 | 10.25 | 50k shots, b=500, K=4, t=9 | 12 | 26 |
| 559 | 10.19 | 50k shots, b=500, K=4, t=10 | 12 | 27 |

**N2_1.30: core-seconds Pareto frontier**

| core-s [measured] | error mHa [derived] | configuration | QPU-s [modeled] | peak MB [measured] |
|---|---|---|---|---|
| 5 | 35.63 | 50k shots, b=500, K=1, t=1 | 12 | 12 |
| 6 | 24.32 | 20k shots, b=500, K=1, t=1 | 6 | 12 |
| 14 | 23.03 | 50k shots, b=500, K=1, t=2 | 12 | 18 |
| 15 | 19.15 | 20k shots, b=500, K=1, t=2 | 6 | 18 |
| 24 | 18.09 | 20k shots, b=500, K=1, t=3 | 6 | 20 |
| 35 | 16.37 | 20k shots, b=500, K=1, t=4 | 6 | 24 |
| 39 | 14.40 | 50k shots, b=500, K=1, t=4 | 12 | 29 |
| 54 | 12.79 | 50k shots, b=500, K=1, t=5 | 12 | 29 |
| 69 | 12.43 | 50k shots, b=500, K=1, t=6 | 12 | 29 |
| 86 | 11.97 | 50k shots, b=500, K=1, t=7 | 12 | 30 |
| 104 | 11.57 | 50k shots, b=500, K=1, t=8 | 12 | 33 |
| 123 | 11.54 | 50k shots, b=500, K=1, t=9 | 12 | 33 |
| 143 | 11.46 | 50k shots, b=500, K=1, t=10 | 12 | 33 |
| 227 | 11.05 | 50k shots, b=500, K=2, t=8 | 12 | 29 |
| 252 | 10.76 | 50k shots, b=500, K=4, t=5 | 12 | 24 |
| 316 | 10.52 | 50k shots, b=500, K=2, t=10 | 12 | 32 |
| 332 | 10.04 | 50k shots, b=500, K=4, t=6 | 12 | 25 |
| 417 | 9.64 | 50k shots, b=500, K=4, t=7 | 12 | 28 |
| 505 | 9.11 | 50k shots, b=500, K=4, t=8 | 12 | 29 |
| 597 | 8.94 | 50k shots, b=500, K=4, t=9 | 12 | 32 |
| 699 | 8.53 | 50k shots, b=500, K=4, t=10 | 12 | 33 |

**N2_2.00: core-seconds Pareto frontier**

| core-s [measured] | error mHa [derived] | configuration | QPU-s [modeled] | peak MB [measured] |
|---|---|---|---|---|
| 8 | 69.56 | 50k shots, b=500, K=1, t=1 | 12 | 12 |
| 18 | 51.74 | 20k shots, b=500, K=2, t=1 | 6 | 11 |
| 20 | 45.43 | 50k shots, b=500, K=1, t=2 | 12 | 17 |
| 34 | 43.05 | 50k shots, b=500, K=1, t=3 | 12 | 19 |
| 48 | 41.55 | 50k shots, b=500, K=1, t=4 | 12 | 21 |
| 66 | 40.39 | 50k shots, b=500, K=1, t=5 | 12 | 21 |
| 83 | 39.82 | 50k shots, b=500, K=1, t=6 | 12 | 21 |
| 100 | 36.79 | 50k shots, b=500, K=1, t=7 | 12 | 21 |
| 117 | 36.75 | 50k shots, b=500, K=1, t=8 | 12 | 21 |
| 135 | 36.63 | 50k shots, b=500, K=1, t=9 | 12 | 21 |
| 154 | 36.39 | 50k shots, b=500, K=1, t=10 | 12 | 21 |

## 2-3. Three tiers: offline oracle, shared fixed, telemetry-only stopping

| tier | what it uses | implementable? | how it is chosen here |
|---|---|---|---|
| **1. Offline per-geometry oracle** | the exact reference energy of each geometry, and every recorded run | **No.** It needs the answer the job is computing. It is an upper bound on savings, not a scheduler. | cheapest configuration reaching the target, per geometry, in-sample |
| **2. Best shared fixed configuration** | nothing at run time; one setting for every job | Yes | the one (shots, b, K, t) reaching the target on all tuning geometries at the lowest total cost, in-sample; plus leave-one-out (LOO) |
| **3. Shared setting + observable stopping** | only the job's own best energy per iteration (no reference) | Yes | one (shots, b, K, delta) for all jobs, in-sample; a job stops after 2 consecutive iterations each improving by < delta (delta in [0.1, 0.3, 1.0, 3.0] mHa), else at the 10-iteration cap. Replayed on the recorded runs (each prefix is exactly what a live run would produce). |
| P1 adaptive policy (Dev B) | telemetry: string statistics, batch spread, gains, measured cost | Yes | **not measured in this report** |

Tier 3 is a deliberately simple practical floor (it adapts only *when to stop*, not shots, b or K). It is not the P1 policy.

Headroom = 1 - (tier-1 total) / (tier-2 total): the most any policy could save over the best shared fixed setting on these runs. *LOO*: the shared configuration is chosen on the other geometries and applied to the held one, closer to how a fixed setting is used in practice.

Common achievable targets: every geometry reaches 36.39 mHa somewhere in the grid, so targets [50.0] mHa are evaluated.

| cost metric | target mHa | tier 2: best shared fixed | tier 2 total | tier 1 total (offline upper bound) | headroom (in-sample) | LOO: tier-2 config chosen on the others, applied to held geometry |
|---|---|---|---|---|---|---|
| core-seconds [measured] | 50.0 | 50k shots, b=500, K=1, t=2 | 47 | 30 | **36%** | N2_1.00: met (15.3 mHa, 2.93x oracle); N2_1.30: met (23.0 mHa, 2.54x oracle); N2_2.00: MISSED (69.6 mHa, 0.41x oracle) |
| QPU-seconds [modeled] | 50.0 | 20k shots, b=500, K=4, t=9 | 18 | 18 | **0%** | N2_1.00: met (15.1 mHa, 1.00x oracle); N2_1.30: met (11.9 mHa, 1.00x oracle); N2_2.00: met (44.0 mHa, 1.00x oracle) |
| time to result, s [measured wall; includes modeled QPU service waited in real time] | 50.0 | 20k shots, b=500, K=4, t=2 | 74 | 53 | **29%** | N2_1.00: met (16.5 mHa, 2.05x oracle); N2_1.30: met (18.4 mHa, 1.83x oracle); N2_2.00: MISSED (70.2 mHa, 0.62x oracle) |
| core-s + 100 x QPU-s [measured + modeled; weight 100 is an assumption] | 50.0 | 20k shots, b=500, K=1, t=3 | 1878 | 1845 | **2%** | N2_1.00: met (16.8 mHa, 1.02x oracle); N2_1.30: met (18.1 mHa, 1.03x oracle); N2_2.00: MISSED (70.2 mHa, 0.96x oracle) |

**Tier comparison.** Tier-3 saving is measured against tier 2 on the same recorded runs. 'Share of headroom' = (tier 2 - tier 3) / (tier 2 - tier 1).

| cost metric | target mHa | tier 2 total | tier 3 total (setting; stop iteration per geometry) | tier 3 saving vs tier 2 | tier 1 total (not implementable) | share of headroom recovered by tier 3 |
|---|---|---|---|---|---|---|
| core-seconds [measured] | 50.0 | 47 | 100 (20k, b=500, K=1, delta=3.0; stops at t=3/4/4) | -114% | 30 | -318% |
| QPU-seconds [modeled] | 50.0 | 18 | 18 (20k, b=500, K=4, delta=0.1; stops at t=6/10/7) | 0% | 18 | - |
| time to result, s [measured wall; includes modeled QPU service waited in real time] | 50.0 | 74 | 122 (20k, b=500, K=1, delta=3.0; stops at t=3/4/4) | -64% | 53 | -218% |
| core-s + 100 x QPU-s [measured + modeled; weight 100 is an assumption] | 50.0 | 1878 | 1900 (20k, b=500, K=1, delta=3.0; stops at t=3/4/4) | -1% | 1845 | -67% |

Tier-1 offline oracle configurations (core-seconds; chosen with the reference energy, so not something a scheduler could pick):

| target mHa | N2_1.00 | N2_1.30 | N2_2.00 |
|---|---|---|---|
| 50.0 | 20k shots, b=500, K=1, t=1 | 50k shots, b=500, K=1, t=1 | 50k shots, b=500, K=1, t=2 |

## 4. Sample, batch, CPU and memory trade-offs

Error after the last iteration (t = 10) [derived] and core-seconds [measured], by shots x b, one table per K. `-` = run not finished or timed out before t.

**N2_1.00, K=1** (error mHa / core-s)

| shots \ b | 500 |
|---|---|
| 20k | 15.50 / 90 |
| 50k | 12.06 / 112 |

**N2_1.00, K=2** (error mHa / core-s)

| shots \ b | 500 |
|---|---|
| 20k | 15.05 / 216 |
| 50k | 10.57 / 268 |

**N2_1.00, K=4** (error mHa / core-s)

| shots \ b | 500 |
|---|---|
| 20k | 15.05 / 441 |
| 50k | 10.19 / 559 |

**N2_1.30, K=1** (error mHa / core-s)

| shots \ b | 500 |
|---|---|
| 20k | 12.31 / 134 |
| 50k | 11.46 / 143 |

**N2_1.30, K=2** (error mHa / core-s)

| shots \ b | 500 |
|---|---|
| 20k | 11.81 / 291 |
| 50k | 10.52 / 316 |

**N2_1.30, K=4** (error mHa / core-s)

| shots \ b | 500 |
|---|---|
| 20k | 11.52 / 633 |
| 50k | 8.53 / 699 |

**N2_2.00, K=1** (error mHa / core-s)

| shots \ b | 500 |
|---|---|
| 20k | 45.50 / 121 |
| 50k | 36.39 / 154 |

**N2_2.00, K=2** (error mHa / core-s)

| shots \ b | 500 |
|---|---|
| 20k | 45.72 / 248 |
| 50k | 38.48 / 376 |

**N2_2.00, K=4** (error mHa / core-s)

| shots \ b | 500 |
|---|---|
| 20k | 43.68 / 532 |
| 50k | - |

Per-iteration cost by b and K, averaged over geometries, shots and iterations:

| b | K | wall per iteration s [measured] | core-s per iteration [measured] | mean max subspace dim | max peak memory MB [measured] |
|---|---|---|---|---|---|
| 500 | 1 | 13.0 | 10.2 | 69,769 | 33 |
| 500 | 2 | 14.9 | 22.7 | 71,696 | 32 |
| 500 | 4 | 15.2 | 45.0 | 77,109 | 33 |

Peak memory over the whole grid: **33 MB** per solve [measured], against a 5000 MB budget.

## 5. Failed and timed-out configurations

Timed out (cap 1200 s per run; finished iterations are kept and used above): 0.

Failed: 0.

Not run yet: 64.

## 6. Is there a plateau after iteration 5?

Per run: improvement from iteration 1 to the last one, how much of it comes after iteration 5, the iteration t90 by which 90% of it was reached, and the largest single-iteration improvement after iteration 5. Iteration-to-iteration differences are observable (the reference is a constant), so an online rule could see them. The window is 10 iterations; nothing beyond is known. Per-run data: `plateau.csv`.

**By geometry**

| geometry | runs | median share of gain after t=5 | range | median gain after t=5, mHa | max gain after t=5, mHa | median t90 | runs with a step > 1 mHa after t=5 |
|---|---|---|---|---|---|---|---|
| N2_1.00 | 6 | 19% | 6% - 25% | 1.12 | 1.91 | 8 | 0 |
| N2_1.30 | 6 | 15% | 6% - 26% | 2.12 | 3.15 | 7 | 1 |
| N2_2.00 | 5 | 12% | 8% - 29% | 2.63 | 4.00 | 7 | 2 |

**By shots**

| shots | runs | median share of gain after t=5 | range | median gain after t=5, mHa | max gain after t=5, mHa | median t90 | runs with a step > 1 mHa after t=5 |
|---|---|---|---|---|---|---|---|
| 20000 | 9 | 14% | 6% - 29% | 1.76 | 3.15 | 7 | 2 |
| 50000 | 8 | 15% | 6% - 25% | 1.96 | 4.00 | 7 | 1 |

**By samples per batch b**

| samples per batch b | runs | median share of gain after t=5 | range | median gain after t=5, mHa | max gain after t=5, mHa | median t90 | runs with a step > 1 mHa after t=5 |
|---|---|---|---|---|---|---|---|
| 500 | 17 | 14% | 6% - 29% | 1.78 | 4.00 | 7 | 3 |

**By batches K**

| batches K | runs | median share of gain after t=5 | range | median gain after t=5, mHa | max gain after t=5, mHa | median t90 | runs with a step > 1 mHa after t=5 |
|---|---|---|---|---|---|---|---|
| 1 | 6 | 14% | 6% - 26% | 2.20 | 4.00 | 8 | 3 |
| 2 | 6 | 14% | 6% - 29% | 1.77 | 2.63 | 7 | 0 |
| 4 | 5 | 16% | 8% - 25% | 1.91 | 2.31 | 7 | 0 |

## 7. Sensitivity to sampling, batches and iteration count

Main effect of a factor = spread (max - min) of the mean error across its levels, averaging over the other factors, at the last iteration all finished runs share. On a partial grid the levels may be unbalanced. Iteration effect = median improvement from t=1 to that iteration. [derived]

| geometry | runs | at t | shots effect mHa (best level) | b effect mHa (best) | K effect mHa (best) | iteration effect mHa (median) | best / worst error mHa |
|---|---|---|---|---|---|---|---|
| N2_1.00 | 6 | 10 | 4.26 (50000) | - | 1.16 (4) | 5.25 | 10.19 / 15.50 |
| N2_1.30 | 6 | 10 | 1.71 (50000) | - | 1.86 (4) | 13.38 | 8.53 / 12.31 |
| N2_2.00 | 5 | 10 | 7.53 (50000) | - | 2.74 (1) | 19.75 | 36.39 / 45.72 |

## 8. Why the observable stopping rule does poorly, and candidate signals

Remaining gain = (best energy where the rule stops) - (best energy at the last recorded iteration), a difference of the job's own energies, so it needs no reference. 'Premature' = more than 1 mHa still to come within the recorded window. [derived, replayed]

| delta mHa | runs | rule fired | median stop t | median remaining mHa | max remaining mHa | premature (> 1 mHa left) |
|---|---|---|---|---|---|---|
| 0.1 | 17 | 5 | 10 | 0.00 | 0.58 | 0 |
| 0.3 | 17 | 9 | 10 | 0.00 | 0.68 | 0 |
| 1.0 | 17 | 17 | 6 | 1.11 | 3.57 | 9 |
| 3.0 | 17 | 17 | 4 | 3.16 | 5.16 | 13 |

Candidate observable signals at iteration t, scored against the remaining gain. Spearman rho > 0 and AUC > 0.5 mean the signal is larger when more improvement is still to come (AUC for 'more than 1 mHa still to come'). Points from the same run are not independent, so treat these as descriptive, not as significance tests. The pooled rho is inflated because remaining gain falls with t by construction; the within-t rho removes that. `batch_spread` exists only for K > 1.

| signal | points | runs | Spearman rho (pooled) | rho within same t (median over t) | AUC (> 1 mHa left) | points with > 1 mHa left |
|---|---|---|---|---|---|---|
| last_gain_mha | 119 | 17 | 0.77 | 0.67 (7 t) | 0.87 | 77 |
| dim_growth | 119 | 17 | 0.68 | 0.24 (7 t) | 0.86 | 77 |
| batch_spread_mha | 77 | 11 | 0.59 | 0.54 (7 t) | 0.76 | 48 |
| predicted_remaining_mha | 119 | 17 | -0.21 | 0.13 (6 t) | 0.41 | 77 |

## Limits: what these numbers do not show

- **One seed per configuration.** The oracle picks the cheapest configuration that reached the target with this seed; part of its advantage can be luck (winner's curse), which inflates headroom. Seed variation has not been measured.
- **In-sample.** Oracle and shared fixed are both chosen on these 3 tuning geometries. Held-out geometries were not run. The LOO column is the only out-of-sample check, and it uses 2 geometries to pick a setting.
- **Tier 1 is not a scheduler.** It picks settings with the exact answer in hand, so it bounds what any policy could save; an online policy must find settings from telemetry and pays for exploring. Reaching a fraction of this headroom is the realistic aim.
- **Grid only.** Settings between grid points, shots added between iterations, threads > 1 per batch and max_dim caps were not run.
- **Single job.** No contention between jobs; multi-tenant effects are not measured here.
- QPU time is modeled (2 s overhead + 0.2 ms/shot), not hardware time. The weight 100 in the combined metric is an assumption.
