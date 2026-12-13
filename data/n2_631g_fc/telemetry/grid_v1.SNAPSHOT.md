# grid_v1: COMPLETE, 81 of 81 runs

The error-vs-cost grid (`configs/grid_error_cost.toml`, runner `scripts/error_cost_grid.py`).
- **Complete:** 2026-12-13.
- **This file** keeps its earlier name: it replaces the partial-snapshot note committed with the first 24 runs
  (`70ef5ab`).

## Contents
- **`grid_v1/runs/<run_id>/`:** one folder per run, 81 in all.
  - Each holds `config.json`, `telemetry.jsonl` and `summary.json`.
  - A run folder is final: the runner renames a run into place only after it ends, and never writes to it again.
- **`grid_v1/index.jsonl`:** 81 lines, one per finished run, in completion order.
- **`grid_v1/manifest.json`:** the manifest of the **restart**. Code `70ef5ab`, flagged dirty; launched
  2026-12-13 15:11 +0530, pid 54812.
- **`grid_v1/manifest.20261213-151117.json`:** the manifest of the **original launch**. Code `473d198`, clean;
  launched 2026-12-12 21:54 +0530. The runner set it aside when it restarted.
- **Grid:** 3 tuning geometries (N2_1.00, N2_1.30, N2_2.00) × shots {20k, 50k, 100k} × samples_per_batch
  b {500, 1000, 2000} × batches K {1, 2, 4}.
  - Every run: threads_per_batch 1, 10 iterations, job seed 11.
  - Held-out geometries are never run by this grid.

## Run history
- **Runs 1–64** (index order) ran under the original launch at code `473d198`.
- **Interruption.** The grid stopped on 2026-12-13 at 13:47 during run 65 (`N2_1.30_s50000_b2000_K1_p1_seed11`).
  - The stop was attributed to host sleep, per the Windows event log.
  - The partial attempt is **not** in this dataset. Its folder never reached `runs/`, and it is kept only in the
    analysis backup.
- **Restart.** Runs 65–81 (all b = 2000 at 50k and 100k shots) ran after the restart at code `70ef5ab`. Run 65 was
  rerun from the start.
- **Code.** `70ef5ab` differs from `473d198` only by the 24-run snapshot data; there is no code change.
  - The runner's dirty flag counts modified tracked files only. At the restart, those were grid data files.
  - Each run's `config.json` records the commit it ran under.
- **Integrity check (2026-12-13).**
  - 81/81 planned runs; all status ok; stop reason max_iterations; 10 iterations; seed 11.
  - No failed or temporary folders.
- **Hashes of runs 1–64.** Their files are recorded in `docs/prereg/D64_manifest.sha256`. That manifest belongs to
  an unapproved draft; it records the files and implies no approval.

## Caveats
- **One seed (11) for every configuration**, with one shot pool per geometry. Run-to-run and pool-to-pool
  variability are not measured.
- **Single job per run**, with no contention: 1 thread per batch, up to 4 cores.
  - Classical times are MEASURED.
  - QPU time is MODELED: 2 s + 0.2 ms per shot.
- **Job completion time (JCT) and iteration times** use `time.perf_counter`, so they do not count WSL VM pauses.
- **Wall-clock gaps.** The runner's `wall_s` in `index.jsonl` uses the wall clock and does count pauses. 15 runs have
  `wall_s` − JCT > 60 s, consistent with host standby before standby was disabled on 2026-12-13:

  | run | wall_s (s) | JCT (s) |
  |---|---|---|
  | N2_1.00_s100000_b2000_K1_p1_seed11 | 660 | 313 |
  | N2_1.00_s100000_b2000_K2_p1_seed11 | 1307 | 282 |
  | N2_1.00_s20000_b2000_K1_p1_seed11 | 1020 | 98 |
  | N2_1.00_s20000_b2000_K4_p1_seed11 | 619 | 139 |
  | N2_1.30_s100000_b2000_K1_p1_seed11 | 835 | 457 |
  | N2_1.30_s100000_b2000_K2_p1_seed11 | 1098 | 494 |
  | N2_1.30_s20000_b1000_K2_p1_seed11 | 450 | 266 |
  | N2_1.30_s20000_b1000_K4_p1_seed11 | 1034 | 291 |
  | N2_1.30_s20000_b2000_K1_p1_seed11 | 1168 | 252 |
  | N2_1.30_s20000_b2000_K2_p1_seed11 | 722 | 384 |
  | N2_2.00_s100000_b1000_K2_p1_seed11 | 1601 | 361 |
  | N2_2.00_s100000_b500_K2_p1_seed11 | 35861 | 218 |
  | N2_2.00_s20000_b1000_K1_p1_seed11 | 1030 | 105 |
  | N2_2.00_s20000_b2000_K1_p1_seed11 | 1043 | 118 |
  | N2_2.00_s20000_b2000_K2_p1_seed11 | 1011 | 86 |

  A pause can still disturb the individual solve that was running when it happened. For example,
  `N2_2.00_s100000_b500_K2` iteration 5 took ~29 s against ~20 s around it.
  - `docs/replay_calibration_plan.md` §4.2 defines a per-run timing-quality flag: a solve more than 25% off the run's
    own log(solve) ~ log(dim) fit.
  - Use that flag before drawing timing conclusions from these runs.
- **Errors vs the exact reference** may be computed only in `qcs/eval/` (repo rule).

## Analyses of this dataset
- **Primary descriptive analysis: all 81 runs** (decision, 2026-12-13).
- **Earlier analyses** used subsets while the grid was running: 24, 54, then the first 64 runs (D64).
  - They are earlier results, not results of this dataset.
  - Any number taken from them must say which subset it came from.
- **`docs/PREREGISTRATION.md`** is an unapproved draft written while run 65 was running. It did not govern how these
  runs were designed or executed.

## Permitted use
- Descriptive analysis.
- Validating prediction models against real telemetry, reporting the prediction error.
- **Do not tune or rank policies on this dataset** without explicit approval.
