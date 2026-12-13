# grid_v1: descriptive analysis of all 81 runs

**Status: descriptive analysis of the completed grid_v1 dataset (81/81 runs). Not peer reviewed. Not reviewed by Dev B. No policy is tuned, ranked or evaluated on held-out data here.**
This is the primary descriptive analysis. It uses every run, as the user decided on 2026-12-13. Earlier analyses on 64, 54, 21 and 17 runs remain in `results/sqd_analysis/`, `results/analysis_54/`, `results/analysis_prelim/` and `results/headroom_prelim/`. They are superseded by this report and were left unchanged. The draft preregistration (`docs/PREREGISTRATION.md`, unapproved) did **not** govern this dataset or this analysis.

## 1. Data and methodology

**Dataset.** `data/n2_631g_fc/telemetry/grid_v1`, committed on `feat/runtime-error-cost` (64a67a8).

| Check | Result |
|---|---|
| Run directories / index lines | 81 / 81 |
| Status `ok` | 81 / 81 (0 failed) |
| Iterations per run | 10 for every run (810 run-iterations) |
| Code commit | 473d198 for runs 1–64; 70ef5ab for the final 17 runs. The dirty tree contained tracked data files only, and the solver code is identical |
| Grid | 3 geometries (1.00, 1.30, 2.00 Å; the tuning split only) × shots {20k, 50k, 100k} × samples per batch b {500, 1000, 2000} × batches K {1, 2, 4} |
| Fixed | problem n2_631g_fc (16 orbitals, 10 electrons, frozen core), seed 11, 1 thread per batch, 10 iterations, no early stop |

**Data labels used throughout:**
- **[measured]** classical times (solve, iteration wall, JCT) and core-seconds. core-seconds is *allocated* core time: K cores × the iteration's wall time.
- **[modeled]** QPU time: 2 s + 0.2 ms per shot. It is never measured. `verify.py` confirms every quantum record matches the formula.
- **[derived]** energy error against the FCI reference, in mHa. It is computed only through `qcs.eval`.
- **[observable]** what a scheduler could see at run time: dims, strings, energies, batch spread.

**Pipeline.**
1. Five committed analysis modules (`qcs/eval/{headroom,relative_targets,budget,subspace,sqd_behaviour}.py` at f745682, not reviewed by Dev B) ran unchanged on all 81 runs. Output is in `modules/`.
2. `scripts/supplementary.py` computes the tables and figures the modules lack. Output is in `supplementary/`.
3. `scripts/verify.py` recomputes the headline numbers straight from the raw telemetry files, without the modules. Output is `verification.json`.

Every number below was recalculated from the 81 runs. **No number is carried over from earlier analyses.**

**Aggregation.** Unless stated otherwise:
- "Median" is over runs, at the run's final iteration (t = 10).
- "Per-iteration" medians are over (run, iteration) pairs.
- With one seed per setting, no run-to-run variance can be estimated (see Limitations).

## 2. Data quality: host standby and timing anomalies (kept, not removed)

**15 runs with host standby.** These runs have runner wall-clock time (`wall_s`) more than JCT + 60 s. The laptop slept during them. JCT uses `perf_counter`, which stops while the VM is paused, so JCT and core-seconds exclude the standby gap. `wall_s` includes it.

| run | wall_s | JCT (s) | gap (s) |
|---|---:|---:|---:|
| N2_1.00_s100000_b2000_K1 | 660 | 313 | 347 |
| N2_1.00_s100000_b2000_K2 † | 1307 | 282 | 1024 |
| N2_1.00_s20000_b2000_K1 † | 1020 | 98 | 922 |
| N2_1.00_s20000_b2000_K4 | 619 | 139 | 480 |
| N2_1.30_s100000_b2000_K1 | 835 | 457 | 378 |
| N2_1.30_s100000_b2000_K2 | 1098 | 494 | 604 |
| N2_1.30_s20000_b1000_K2 | 450 | 266 | 184 |
| N2_1.30_s20000_b1000_K4 | 1034 | 291 | 743 |
| N2_1.30_s20000_b2000_K1 † | 1168 | 252 | 916 |
| N2_1.30_s20000_b2000_K2 | 722 | 384 | 338 |
| N2_2.00_s100000_b1000_K2 | 1601 | 361 | 1239 |
| N2_2.00_s100000_b500_K2 † | 35861 | 218 | 35643 |
| N2_2.00_s20000_b1000_K1 † | 1030 | 105 | 924 |
| N2_2.00_s20000_b2000_K1 | 1043 | 118 | 925 |
| N2_2.00_s20000_b2000_K2 | 1011 | 86 | 926 |

† The run is also a timing anomaly.

**8 timing-anomaly runs.** Each has at least one batch solve whose time is more than 25% off the run's own log(solve) ~ log(dim) fit. Every anomaly is a slowdown, with worst ratios 1.28–1.47. Five of the eight are also standby runs.

| run | solves | off by >25% | worst ratio |
|---|---:|---:|---:|
| N2_1.00_s100000_b1000_K4 | 40 | 5 | 1.38 |
| N2_1.00_s100000_b2000_K2 | 20 | 12 | 1.45 |
| N2_1.00_s20000_b1000_K2 | 20 | 4 | 1.47 |
| N2_1.00_s20000_b2000_K1 | 10 | 2 | 1.29 |
| N2_1.30_s100000_b500_K2 | 20 | 2 | 1.38 |
| N2_1.30_s20000_b2000_K1 | 10 | 3 | 1.39 |
| N2_2.00_s100000_b500_K2 | 20 | 2 | 1.45 |
| N2_2.00_s20000_b1000_K1 | 10 | 1 | 1.28 |

**What they affect.**
- **Energies and errors: not affected.** The solver is deterministic given the seed and the samples, and timing does not feed back into the algorithm.
- **Wall-clock `wall_s`:** unusable for the 15 standby runs. No result below uses `wall_s`.
- **JCT and core-seconds:** possibly inflated for the 8 anomaly runs. This is a contention or resume effect.

**Sensitivity analysis** (per-iteration core-s, medians, [measured]):

| exclusion | runs | α in solve ∝ dim^α (R², n solves) | b2000 K4 core-s/iter (n) | b1000 K2 core-s/iter (n) |
|---|---:|---|---|---|
| none (all 81) | 81 | 0.636 (0.63, 1890) | 122.8 (90) | 46.5 (90) |
| without standby | 66 | 0.632 (0.61, 1610) | 139.6 (80) | 43.1 (70) |
| without anomalies | 73 | 0.648 (0.67, 1740) | 122.8 (90) | 50.0 (80) |
| without both | 63 | 0.632 (0.65, 1530) | 139.6 (80) | 45.1 (60) |

The scaling exponent moves by at most 0.012. Per-cell cost medians move by up to 14%, and almost all of that comes from **composition**: the standby runs are mostly 20k-shot runs, which have smaller subspaces and cheaper iterations, so dropping them raises the median. The anomalies are not driving it. **Conclusion:** the timing results are robust to these runs at the resolution reported here. Every table uses all 81 runs.

## 3. Results

### 3.1 Energy error across geometries [derived]
Error after iteration 10, n = 27 runs per geometry.

| geometry | best | median | worst | best setting (core-s) | median at t = 1 | runs ≤ 1.6 mHa |
|---|---:|---:|---:|---|---:|---:|
| 1.00 Å | 7.61 | 9.73 | 15.50 | 100k, b2000, K2 (504) | 15.85 | 0 |
| 1.30 Å | 5.05 | 9.03 | 12.31 | 100k, b2000, K4 (1980) | 15.81 | 0 |
| 2.00 Å | 26.32 | 33.87 | 46.27 | 100k, b2000, K1 (346) | 48.94 | 0 |

- **No run reaches chemical accuracy (1.6 mHa).** The best run at any geometry is still 3× above it.
- The stretched geometry, 2.00 Å, is 3–5× worse than the other two at every setting.
- **Tutorial setting** (100k, b1000, K2, 5 iterations): 10.03 / 10.20 / 28.15 mHa at 185 / 236 / 300 core-s [measured].

Figure: `supplementary/fig1_final_error_by_setting.png`. *Each dot is one run (27 per row); the bar is the median of the 9 runs at that level. Columns group the same runs by shots, b or K, so the other two factors vary within each column. The y-scale differs by row.*

### 3.2 Effects of shots, b and K [derived]
Range of the 9-run medians across the 3 levels of each factor, at t = 10, in mHa:

| geometry | shots | b | K |
|---|---:|---:|---:|
| 1.00 Å | 6.82 | 0.98 | 0.83 |
| 1.30 Å | 1.58 (non-monotone) | 4.46 | 0.96 |
| 2.00 Å | 19.46 | 2.52 | 0.00 |

- **Shots dominate at 1.00 and 2.00 Å.** At 20k shots, many runs end on the same error regardless of b or K: 15.03 mHa at 1.00 Å and 46.27 at 2.00 Å, visible as flat rows of dots in Fig 1. This is consistent with saturation. At 20k shots, b = 1000 and b = 2000 draw the same iteration-0 string set at K = 1:
  - 262 strings at 1.00 Å;
  - 166 at 2.00 Å;
  - 243 at 2.00 Å, 50k.
  
  Once b reaches the number of distinct configurations, a larger b adds nothing.
- **At 1.30 Å, b matters most.** The b = 2000 median is 7.0 mHa versus 11.5 at b = 500.
- **Paired K effect** (same shots and b; K > 1 minus K = 1; 9 pairs each):

| geometry | K | median Δ error (mHa) | better than K = 1 | median core-s ratio |
|---|---:|---:|---:|---:|
| 1.00 Å | 2 | 0.00 | 4 / 9 | 2.30× |
| 1.00 Å | 4 | −0.09 | 6 / 9 | 4.97× |
| 1.30 Å | 2 | −0.58 | 8 / 9 | 2.30× |
| 1.30 Å | 4 | −1.52 | 8 / 9 | 4.96× |
| 2.00 Å | 2 | 0.00 | 2 / 9 | 2.23× |
| 2.00 Å | 4 | 0.00 | 4 / 9 | 4.99× |

  **Extra batches cost 2.2–5× the core-seconds.** They give a consistent gain only at 1.30 Å, of 0.6–1.5 mHa. At the other two geometries the median gain is zero.

### 3.3 Energy error versus subspace dimension [derived vs observable]
Fit: log10(error) ~ log10(dim of the lowest-energy batch), over all (run, iteration) points, n = 270 per geometry. Source: the `subspace` module; `verify.py` reproduces it exactly.

| geometry | slope | R² | median residual factor |
|---|---:|---:|---:|
| 1.00 Å | −0.45 | 0.89 | ×1.09 |
| 1.30 Å | −0.48 | 0.93 | ×1.09 |
| 2.00 Å | −0.41 | 0.97 | ×1.04 |

- **Subspace dimension explains most of the error variance at all three geometries.** Doubling the dimension cuts the error by roughly 25% (2^−0.45).
- Once dimension is accounted for, the setting adds little: ratios of a setting's actual to fitted error lie between 1.01 and 1.14.
- Pairs of batches compared within an iteration (`sqd_behaviour`): the larger subspace has the lower energy in 70 of 125 pairs. This is a weak tendency, not a rule.

Figures: `modules/subspace/subspace_error_vs_dim.png` and `modules/sqd_behaviour/fig_a_error_vs_dim_by_iteration.png`.

### 3.4 Iterations and diminishing returns
| | 1.00 Å | 1.30 Å | 2.00 Å |
|---|---:|---:|---:|
| median share of total gain (t1→t10) from t1→t2 | 39% | 45% | 40% |
| median share of total gain after t = 5 | 16% | 17% | 16% |
| median t90 (iteration reaching 90% of the gain) | 6 | 7 | 7 |
| median gain per core-s, decay from t2 to t10 | 60× | 32× | 51× |
| runs with a >1 mHa step after t = 5 | 2 | 4 | 6 |

Source: `supplementary.json → iterations`; n = 27 runs per geometry, medians over runs.

- Only 1 of 729 iteration steps gives zero gain. Gains keep coming but shrink fast.
- **The first iteration's jump depends on b.** Median error drop from iteration 1 to 2, for b = 500 / 1000 / 2000:
  - 1.00 Å: 2.45 / 1.21 / 0.63 mHa;
  - 1.30 Å: 5.92 / 3.34 / 1.85 mHa;
  - 2.00 Å: 8.15 / 2.37 / 1.90 mHa.
  
  All 8 jumps larger than 8 mHa are at b = 500. A small b starts worse and recovers through carryover.
- **The stopping rule in the `headroom` module** stops after a gain below delta. It is premature, leaving more than 1 mHa on the table:
  - delta = 1.0 mHa: 40 of 81 runs;
  - delta = 3.0 mHa: 62 of 81 runs.
- How well observable signals predict "more than 1 mHa remaining" (ROC AUC, in-sample, descriptive only):

  | signal | AUC |
  |---|---:|
  | last gain | 0.89 |
  | dimension growth | 0.88 |
  | batch spread | 0.76 |
  | the convergence model's predicted remaining gain | 0.51 (no better than chance) |

Figure: `supplementary/fig2_iterations_and_diminishing_returns.png`. *Left: median error per iteration, with a 10–90th percentile band, 27 runs per geometry. Right: median improvement of the job's own best energy per core-second, on a log scale.* Also `modules/sqd_behaviour/fig_c_gain_per_core_second.png`.

### 3.5 Runtime and core-second costs [measured]; QPU [modeled]
Per-iteration cost, medians, n = 90 (run, iteration) pairs per cell:

| b | K | core-s / iter | wall s / iter |
|---:|---:|---:|---:|
| 500 | 1 | 12.8 | 13.4 |
| 500 | 2 | 28.4 | 14.7 |
| 500 | 4 | 62.9 | 17.1 |
| 1000 | 1 | 20.2 | 20.9 |
| 1000 | 2 | 46.5 | 24.2 |
| 1000 | 4 | 93.9 | 24.6 |
| 2000 | 1 | 22.5 | 23.4 |
| 2000 | 2 | 54.5 | 27.6 |
| 2000 | 4 | 122.8 | 31.5 |

- **Core-seconds scale with K (×2.2–5.5); wall time grows only 10–35%.** Batches run in parallel, but the slowest batch sets the pace and adds a straggler cost.
- Solve time scales as dim^0.64 (R² 0.63, n = 1890 solves).
- Sample preparation and recovery take 2–4% of wall time.
- Totals per run:
  - core-seconds: min 90, median 419, max 1980 [measured];
  - peak memory: 105 MB [measured];
  - modeled QPU time as a share of JCT: median 5.5% (range 1.5–16%, n = 81) [modeled ÷ measured]. **In this regime the classical side is the dominant cost.**
- **Cost to reach a fixed error** (`sqd_behaviour` reach):

  | geometry | target | core-s to reach it |
  |---|---|---|
  | 1.30 Å | 15.1 mHa | 12–192 |
  | 1.30 Å | 10.1 mHa | 28–558 (about 20×) |
  | 1.00 Å | 9.6 mHa | 48–1068 (about 22×) |

  **The choice of setting changes the cost to a given accuracy by about 20×.**

Figures: `supplementary/fig3_cost_per_iteration_by_b_K.png` (*bars show medians; whiskers show the interquartile range*) and `supplementary/fig5_error_vs_core_seconds.png` (*all 810 run-iterations*).

### 3.6 Duplicate batches [observable]
A batch counts as a duplicate when another batch in the same iteration has the same dimension and the same energy, to within 1e-10 Ha. String sets are not logged, so this is inferred. Duplicate core-s = iteration core-s × (K − distinct) / K. Scope: K > 1 runs only (54 runs, 540 iterations).

| definition | 81 runs | first 64 runs (D64) |
|---|---:|---:|
| new: (dim, energy) duplicates | **18.4%** | 13.2% |
| old: all K batches identical | 18.2% | 12.8% |

- 172 of 540 iterations contain a duplicate.
- Duplicate share by iteration: 23% at t = 1, 20% at t = 2, 18% later.
- Duplicates are all-or-nothing by setting. They occur where the number of distinct configurations does not exceed b:
  - 1.00 Å: 20k with b1000 or b2000, and 50k with b2000;
  - 2.00 Å: 20k with b1000 or b2000, 50k with b1000 or b2000, and 100k with b2000;
  - 2.00 Å, 20k b500: partly, 12 of 20 iterations;
  - **1.30 Å: never.**
- In affected settings, about 67–70% of K > 1 core-seconds is spent on duplicates.

Figure: `supplementary/fig4_duplicate_batches.png`. *Share of K > 1 core-seconds spent on duplicate batches, by b and shots; a missing bar means 0%.*

### 3.7 Other findings
- **One string explains a large error gap at 2.00 Å** (`sqd_behaviour`, iteration-0 batches). Batches that contain α-string 227 (excitation 2+3+4 → 5+6+7) have errors of 48.9–58.2 mHa, n = 27. Batches that lack it have errors of 68.6–70.2 mHa, n = 8. Subspace sizes are similar in both groups (156–173 strings). The smallest separation between the groups is 10.3 mHa.
- **Configuration recovery at 50k** adds 65 / 174 / 43 new strings per pass (1.00 / 1.30 / 2.00 Å). The union over 5 passes is 132 / 316 / 83.
- **Batch energy spread** (median, iteration 1 / later), in mHa:
  - 1.00 Å: 1.31 / 0.04;
  - 1.30 Å: 3.08 / 0.22;
  - 2.00 Å: 0.0 / 0.0, with a 90th percentile of 18.5 at iteration 1.

  After iteration 1, batches in a run converge to nearly the same energy.
- **Headroom: oracle versus fixed settings** (`headroom`, `relative_targets` and `budget`; descriptive, not a policy evaluation):
  - With absolute targets shared by all three geometries, only 30 and 50 mHa are feasible, because 2.00 Å cannot do better. At those targets the per-geometry oracle saves 60% and 32% of core-seconds against the best fixed setting.
  - Leave-one-out fixed tuning always misses the 2.00 Å target.
  - With relative targets (frac 0.75 → 9.67 / 7.74 / 31.98 mHa), the core-second headroom is 46%; other relative choices give 43–64%.
  - With a shared budget, the oracle allocation gains 0–31% over a shared fixed setting, mostly 2–14% at budgets ≥ 80 core-s.
  - Greedy allocation beats round-robin in 40 of 193 cases and ties in 118.

## 4. Reassessment of earlier (64-run) conclusions
| Earlier claim (`results/sqd_analysis`, D64) | 81-run result | Verdict |
|---|---|---|
| Best errors 7.9 / 7.4 / 26.7 mHa | 7.61 / **5.05** / 26.32 | **Changed.** All improved, from b = 2000 runs at 50k and 100k shots. The largest change is at 1.30 Å |
| No run reaches chemical accuracy | 0 of 81 | Holds |
| Error follows subspace dimension (R² 0.84 / 0.87 / 0.74) | R² 0.89 / 0.93 / 0.97 | **Holds, and is stronger** |
| About 38× cost range to reach 12.4 mHa (12 / 115 / 453 core-s) | About 20× at 10.1 mHa (1.30 Å) and 22× at 9.6 mHa (1.00 Å) | Holds qualitatively. **The 38× figure does not carry over.** It was for a different target and subset; quote about 20× |
| Duplicate batches waste 12.9% of K > 1 core-s | 18.2% (old definition) / 18.4% (new) | **Changed.** The increase comes from the new b = 2000 runs, not from the definition (D64 under the old definition = 12.8%) |
| "About 19 mHa from one string" at 2.00 Å | Minimum separation 10.3 mHa; range midpoints about 15 mHa; extremes 21 mHa | **Overstated.** The module's gap is 10.3 mHa in both the D64 and the 81-run data. Use "at least 10 mHa" |
| More batches help | Only at 1.30 Å (8 of 9 pairs); median 0 elsewhere, at 2.2–5× core-s | **Qualified.** Geometry-dependent; not a general benefit |
| Diminishing returns after about 5 iterations | 16–17% of the gain after t = 5; gain per core-s decays 32–60× | Holds |
| Stopping on a small last gain is premature | 40 of 81 (delta 1) and 62 of 81 (delta 3) stop with > 1 mHa left | Holds |
| Oracle-versus-fixed headroom is modest | 32–64% on core-s depending on target; budget gains mostly 2–14% | Holds. It depends strongly on the choice of target |

## 5. Limitations
1. **One seed per setting.** There are no error bars across repetitions. Differences under about 0.5 mHa between single runs should not be interpreted.
2. **One molecule, three geometries, tuning split only.** Nothing here speaks to held-out geometries (1.10 and 1.60 Å) or to other molecules.
3. **Fixed 10 iterations, no adaptive policy.** All "stopping" and "oracle" numbers are post-hoc and in-sample. **They are upper bounds on what a scheduler could gain, not results for one.**
4. **QPU time is modeled**, using a linear model with no queueing, noise or calibration drift. **Sampling is a statevector simulation (ffsim LUCJ) with synthetic, independent bit-flip noise (p = 0.01)**, not hardware noise, so configuration recovery is exercised far less than on real hardware (about 73% of shots have the right electron count in the synthetic 1.00 Å pool, against 0.65% in the public hardware samples of `experiments/07_realdata_n2_631g`). *(Corrected 2026-12-14: this line originally said "noiseless statevector simulation", which was inaccurate; no number in this report depends on it.)*
5. **Duplicates are inferred** from (dim, energy) equality, because string sets are not logged.
6. **Timing caveats.** 15 runs had host standby and 8 had solve slowdowns. Sensitivity analysis shows they do not change the conclusions, but absolute core-second figures carry roughly ±15% uncertainty from host conditions.
7. **Code provenance.** The final 17 runs came from a different commit (70ef5ab). It differs only in tracked data files, but a single-commit campaign would be cleaner.
8. **The analysis modules have not been reviewed by Dev B**, and the D17/all-81 choice departs from the unapproved draft preregistration.

## 6. Files
- `modules/<name>/`: outputs of the committed modules, run unchanged; their console logs are in `modules/<name>.stdout.txt`.
- `supplementary/`: `supplementary.json` and fig1–fig5, produced by `scripts/supplementary.py`.
- `verification.json`: independent recomputation from raw files, produced by `scripts/verify.py`.

Reproduce from `QCS-grid` with:
```
PYTHONPATH=$PWD python -m qcs.eval.<module> data/n2_631g_fc/telemetry/grid_v1 --out results/sqd_analysis_81/modules/<module>
PYTHONPATH=$PWD python results/sqd_analysis_81/scripts/supplementary.py data/n2_631g_fc/telemetry/grid_v1 results/sqd_analysis_81/supplementary
PYTHONPATH=$PWD python results/sqd_analysis_81/scripts/verify.py data/n2_631g_fc/telemetry/grid_v1 results/sqd_analysis_81
```
