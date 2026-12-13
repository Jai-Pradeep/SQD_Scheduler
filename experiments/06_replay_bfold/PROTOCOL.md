# Replay b-fold validation (L2): protocol, written before any fold result was computed

Date: 2026-12-13. Author: Dev A session (Claude Code). Source of design and thresholds:
`docs/replay_calibration_plan.md` (branch feat/runtime-replay-validation, d513b79), approved 2026-12-13.
Nothing below changes a threshold; this file only records how the plan's §3–§5 are implemented.

## Replay under test
- Code: worktree QCS-b3fix, commit 579403d (`qcs/sim/replay.py` with the coverage safeguard), **unmodified**.
- Mode: `energy="recorded"`, `uncovered="flag"`, cost model = default (`data/cost_model.json`, legacy 12-orbital
  alpha and s; `profile_kp.csv` does not exist, so no per-fold cost refit is possible).
- Replay noise seed 0 only (plan §4.2). time_noise default (0.1).
- No recalibration / correction attempt is made in this session (corrections are Dev B's, plan §7).

## Folds (plan §3)
- F1: calibration telemetry = runs with b in {500, 2000}; validation = b = 1000 runs.
- F2: calibration telemetry = runs with b = 1000; validation = b in {500, 2000} runs.
- For each validation run, replay telemetry = calibration runs of the SAME pool (geometry) only.
  The validation run and the other validation runs are never in the telemetry.
- Caveat (stated, not hidden): calibration and validation runs share the same pool and seed 11, so this is L2
  (unseen configuration, same pool), not L3.

## Metrics (plan §4), no reference energies used anywhere
- rho(r,t) = mean(batch_strings) replay / live, t = 0..9. Missing replay iteration = failure.
- c(r) = sum core_seconds replay / live (t = 0..9). j(r) = JCT replay / live, JCT = t_end(last iteration) − arrival
  (taken from summary.json `jct_s` live and replay summary `jct_s`).
- G_X = 1000·(best_energy(t=0) − best_energy(t=9)); dG = G_R − G_L; dE0 = 1000·|E_R(0) − E_L(0)|.
- C3: Kendall tau-b (scipy) of total core_s, live vs replay, over the fold's validation cells, per geometry.

## Acceptance criteria (plan §5, verbatim thresholds), per fold and per geometry
- C1: median_r rho(r,t) in [0.90, 1.10] for every t; every rho(r,t) in [0.80, 1.20]; no missing iteration.
- C2: per (b, K) cell group, median c and median j in [0.85, 1.15]; every c, j in [0.70, 1.30].
- C3: tau-b >= 0.70.
- E1: median |dG| <= 2.0 mHa and median dE0 <= 2.0 mHa. Share with |dG| > 5 mHa reported.
- E2: DEFERRED (pre-registration not approved) → "not evaluated". Outcome A therefore cannot be declared.
- Outcome per fold and geometry: any of C1–C3 fails → C (exploratory only); C1–C3 pass and E1 fails → B;
  C1–C3 and E1 pass → "C1–C3 and E1 pass; E2 pending".
- Coverage: batches outside the calibration runs' recorded d range are counted and reported per fold.
