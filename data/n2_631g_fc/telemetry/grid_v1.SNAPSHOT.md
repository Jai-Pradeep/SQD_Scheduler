# grid_v1: PARTIAL SNAPSHOT, 24 of 81 runs (INCOMPLETE)

The error-vs-cost grid (`configs/grid_error_cost.toml`, runner `scripts/error_cost_grid.py`, code commit `473d198`)
was still running when this snapshot was committed (2026-12-13). Later commits will add the remaining runs.

## Contents
- `grid_v1/manifest.json`: grid spec, git commit, package versions, host. Its `n_runs` (81) and `run_order` describe
  the **planned** grid, not this snapshot.
- `grid_v1/index.jsonl`: the first 24 lines only (one per finished run, in completion order).
- `grid_v1/runs/<run_id>/`: `config.json`, `telemetry.jsonl`, `summary.json` for the 24 runs listed below. Each run
  folder is final: the runner renames a run into place only after it ends and never writes to it again.

Covered: all three tuning geometries (N2_1.00, N2_1.30, N2_2.00); samples_per_batch b = 500 only;
shots 20k and 50k with K = 1, 2, 4; shots 100k with K = 1, 2. **Not yet covered:** 100k shots with K = 4, and all
of b = 1000 and b = 2000. Held-out geometries are never run by this grid.

## Caveats
- One seed (11) for every configuration: run-to-run randomness is not measured.
- Single job per run (no contention), 1 thread per batch, up to 4 cores. Classical times are MEASURED; QPU time is
  MODELED (2 s + 0.2 ms/shot).
- `N2_2.00_s100000_b500_K2_p1_seed11`: its `wall_s` in `index.jsonl` (35,861 s) includes ~10 h while the host slept
  and WSL was paused. Its own telemetry timeline (perf_counter) covers 218 s and is usable; iteration 5 (solves
  ~29 s vs ~20 s around it) may have been disturbed by the pause.
- Errors vs the exact reference may be computed only in `qcs/eval/` (repo rule).

## Permitted use (until the evidence review)
Validate prediction models against real telemetry (report prediction error). **Do not tune or rank policies on
this snapshot.**

## Runs in this snapshot
N2_1.00_s20000_b500_K1_p1_seed11, N2_1.30_s20000_b500_K1_p1_seed11, N2_2.00_s20000_b500_K1_p1_seed11,
N2_1.00_s20000_b500_K2_p1_seed11, N2_1.30_s20000_b500_K2_p1_seed11, N2_2.00_s20000_b500_K2_p1_seed11,
N2_1.00_s20000_b500_K4_p1_seed11, N2_1.30_s20000_b500_K4_p1_seed11, N2_2.00_s20000_b500_K4_p1_seed11,
N2_1.00_s50000_b500_K1_p1_seed11, N2_1.30_s50000_b500_K1_p1_seed11, N2_2.00_s50000_b500_K1_p1_seed11,
N2_1.00_s50000_b500_K2_p1_seed11, N2_1.30_s50000_b500_K2_p1_seed11, N2_2.00_s50000_b500_K2_p1_seed11,
N2_1.00_s50000_b500_K4_p1_seed11, N2_1.30_s50000_b500_K4_p1_seed11, N2_2.00_s50000_b500_K4_p1_seed11,
N2_1.00_s100000_b500_K1_p1_seed11, N2_1.30_s100000_b500_K1_p1_seed11, N2_2.00_s100000_b500_K1_p1_seed11,
N2_1.00_s100000_b500_K2_p1_seed11, N2_1.30_s100000_b500_K2_p1_seed11, N2_2.00_s100000_b500_K2_p1_seed11
