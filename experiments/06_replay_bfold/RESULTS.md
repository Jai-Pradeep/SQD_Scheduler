# Replay b-fold validation (L2): results

Protocol: PROTOCOL.md (sha256 2d01ba80…, written 2026-12-13 22:37 before any fold was run). Thresholds are the
unchanged §5 criteria of docs/replay_calibration_plan.md. Replay = QCS-b3fix 579403d, unmodified, recorded energy,
legacy 12-orbital cost model, replay seed 0. One attempt; no recalibration. Raw rows: F1_rows.json, F2_rows.json;
per-geometry evaluation: results.json; log: run.log. No reference energies used.

## Outcome: C (exploratory only) in both folds at all three geometries

| Fold | Geometry | C1 strings | C2 cost/JCT | C3 cost order | E1 energy | Outcome |
|---|---|---|---|---|---|---|
| F1 (val b=1000) | 1.00 | FAIL | FAIL | pass (tau 0.89) | pass | C |
| F1 | 1.30 | FAIL | FAIL | pass (tau 1.00) | FAIL (dE0) | C |
| F1 | 2.00 | FAIL | FAIL | pass (tau 1.00) | FAIL | C |
| F2 (val b=500,2000) | 1.00 | FAIL | FAIL | pass (tau 0.90) | FAIL | C |
| F2 | 1.30 | FAIL | FAIL | pass (tau 0.90) | FAIL | C |
| F2 | 2.00 | FAIL | FAIL | pass (tau 0.89) | FAIL | C |

E2 not evaluated (deferred). Timing-flag sensitivity not computed (flag lists not stored per run); it cannot
change C1, which involves no timing.

## Numbers
- C1 (need median rho in [0.90,1.10] at every t and all rho in [0.80,1.20]). Median rho at t=9:
  F1 0.78 / 0.75 / 0.67; F2 0.75 / 0.75 / 0.67 (1.00 / 1.30 / 2.00 A). rho outside [0.8,1.2]:
  F1 33/90, 34/90, 78/90; F2 82/180, 100/180, 124/180. No missing iterations.
- C2 (need medians in [0.85,1.15]): median core-s ratio c by cell ranges F1 0.56–0.86, F2 0.56–1.06;
  falls with b and K (lowest at b=2000,K=4: 0.55–0.56). Cells that pass C2 in full (all K=1): F2 b500 K1 at all
  three geometries (medians 0.92–1.06) and F1 1.00 b1000 K1 (0.86 / 0.86). F2 1.00 b500 K2 has medians inside
  but one run at c = 0.68.
  All other cells fail on the median. C2 is per geometry, so it fails everywhere.
- C3 Kendall tau-b of total core-s: 0.89–1.00 (F1, 9 cells), 0.885–0.895 (F2, 18 cells). Passes: replay orders
  fixed configurations by cost correctly even though it under-predicts the level.
- E1 (median |dG| <= 2 and median dE0 <= 2 mHa): F1 1.00: 0.68 / 1.67 (pass); F1 1.30: 0.51 / 2.33 (fail on dE0);
  F1 2.00: 5.10 / 7.48; F2: 2.22 / 1.50, 6.87 / 4.27, 6.12 / 3.27 (1.00/1.30/2.00). dG is negative in almost every
  run (replay under-predicts gain); share |dG| > 5 mHa up to 0.83 (F2 2.00).
- Coverage: F1 2.00: 3 runs with 70 batches below the calibration d range; F2: 12 / 9 / 11 runs with
  178 / 99 / 147 batches below range. Energies for those batches are flat-held (optimistic) and E1 there is contaminated.

## Interpretation (limits)
- Replay is not fit for quantitative cost or accuracy estimates, even for fixed policies on these pools
  (plan §6 outcome C). It does preserve the cost *order* of fixed configurations (C3).
- The dominant failure is structural (C1: recovery-driven string growth missing), not a calibration-data issue,
  so more careful fitting alone is unlikely to pass; the plan §7 corrections (Dev B) are required.
- L2 only: same pool and seed between calibration and validation. Even a pass would not validate adaptive policies.
