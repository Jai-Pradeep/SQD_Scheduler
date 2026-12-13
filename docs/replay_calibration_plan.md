# Replay calibration and validation plan (for Tejas)

Owner of the simulator code: Dev B (`qcs/sim`, `qcs/models`, `qcs/eval`). Dev A supplies data.
Status: approved by Jai 2026-12-13, for implementation planning and model calibration. It was fixed before any
recalibration result was seen. **No policy tuning, comparison or ranking is authorized**; that needs replay to pass
§5 and Jai's explicit approval.

## 1. Current evidence (unmodified replay vs live, 74 grid_v1 runs, seed 11)
Each run was replayed with FixedPolicy at its own (shots, b, K). Energies came from recorded curves of the other 73
runs: the run itself was excluded, but the curves still include the same cell's neighbours, the same pools and the same seed.

| | 1.00 Å | 1.30 Å | 2.00 Å |
|---|---|---|---|
| strings replay/live, iteration 0 → 9 (median over runs) | 0.94 → 0.77 | 0.85 → 0.75 | 0.84 → 0.67 |
| gain over own iteration 0 at iteration 9, replay − live, median [range]\* | −1.9 [−2.6, +0.1] mHa | −3.1 [−6.6, −0.7] | −12.7 [−26.5, −5.2] |
| live per-batch overhead beyond solve, median | 0.05 s | 0.06 s | 0.04 s |
| live prep_s, median [p10, p90] | 0.43 [0.20, 0.79] | 0.84 [0.43, 1.60] | 0.29 [0.16, 0.56] |

- **Allocated core-s** (§4.2) replay/live by (b, K) runs from 0.91 at (500, 1) down to 0.54 at (2000, 4).
- **Correction to an earlier claim.** In `energy="recorded"` mode, replay already takes overhead, prep and the solve
  time scale from the recorded telemetry: medians per geometry (`qcs/sim/energy.py: recorded_curves`). The 0.4 s and
  0.1 s fixture defaults apply only in synthetic mode. So the cost gap is **not** mainly an overhead problem.
- **Likely driver of the cost gap:** the string deficit. Dim ∝ strings², so 0.67² ≈ 0.45 of live dim at 2.00 Å.
  Under the legacy d^0.73 time model that gives ≈ 0.56 of live time, close to the observed 0.54. Two smaller
  contributors are the legacy α and one pooled scale across K (concurrency contention is not separated).
- **Metric caveat.** This first check measured replay's gain from the *live* iteration-0 energy. §4.3 defines the
  corrected metric.

All of §1 is rerun on all 81 runs once the grid ends.

## 2. Three levels of validation (they are not interchangeable)
| Level | What is tested | What it can show |
|---|---|---|
| L1 historical reproduction | Replaying a recorded run with its own recorded energy changes or dims | Only that the simulator's bookkeeping is consistent. **Not evidence of prediction.** Reported, never used for pass/fail. |
| L2 unseen configurations, same pools and seed | Calibrate on some (b) cells, predict others (§3 folds) | Interpolation and extrapolation across configurations, for this one sample pool per geometry |
| L3 unseen pools, seeds, geometries and policies | New-pool replicates, held-out geometries, and live runs of an adaptive policy | Generalization. **Not available yet.** The replicates and held-out runs need approval. An adaptive policy's mid-run action sequences (changing K, b or shots) have no recorded trajectory, so only live runs of that policy can validate replay for it. |

Passing at L2 permits L2-scoped use only (§6). Any claim about adaptive policies needs L3.

**Trace-driven energy** means taking energy *changes* from recorded runs. It reproduces history by construction (L1).
At L2 it must use traces from cells other than the one predicted. It cannot produce traces for action sequences
that were never recorded.

## 3. Data, folds and conditions
- **Data:** grid_v1, 81 runs, seed 11, tuning geometries 1.00 / 1.30 / 2.00 Å. Iteration index t = 0..9 (10 solves).
- **Fold F1:** calibrate on b ∈ {500, 2000} (54 runs); validate on b = 1000 (27 runs). This is interpolation in b.
- **Fold F2:** calibrate on b = 1000 (27 runs); validate on b ∈ {500, 2000} (54 runs). This is extrapolation in b
  and is expected to be harder.
- **Calibration:** every calibrated quantity (growth factors, energy traces or curves, overhead, prep, cost-model
  parameters) is fitted only on the fold's calibration data.
  - For the cost model, that means `profile_kp.csv` rows with the fold's calibration b values only. The profile
    uses iteration-0 subspaces of the same pools; the restriction keeps the validated b out of the fit.
  - b = 250 profile rows may be used in both folds, because no grid run uses b = 250.
- **Reporting:** F1 and F2 are **reported separately, never pooled.**
- **Scope.** F1 tests interpolation in b and F2 tests extrapolation.
  - A criterion that passes in F1 and fails in F2 is a valid interpolation result with a failed extrapolation result.
  - The F2 failure is not hidden and does not erase F1. It **limits the permitted scope** (§6): within the
    calibrated b range only.
  - If F2 fails, it is reported as is. There is no threshold change, and no fitting on F2's validation data.

## 4. Metric definitions
For run r, iteration t, live record L and replay record R. Both come from `telemetry.jsonl` in the runtime's format.

### 4.1 Strings
- S(r, t) = mean over the K batches of `batch_strings`: CI strings per spin sector (alpha count; alpha = beta under
  symmetrize_spin).
- Ratio ρ(r, t) = S_R(r, t) / S_L(r, t). **The reference is live.**
- Evaluated at every t = 0..9 separately.
- Zero or missing counts:
  - S_L is never 0 for a completed live iteration; if it is, the run is reported as a data error.
  - A replay iteration that is missing (replay stopped early) or has S_R = 0 counts as a **failure** for that
    (r, t). It is never dropped.
  - If replay produced more iterations than live, the extra ones are ignored and counted.
- **Semantics (checked in code, 2026-12-13).** Both sides record the number of distinct strings per spin sector of
  each batch: the union of the drawn configurations' alpha and beta strings (symmetrize_spin) plus the carried-over
  strings, after any max_dim cap.
  - Live: `SolveOut.n_strings = len(strs_a)` from `batch_to_ci_strings`.
  - Replay: `len(strings)` from `SubspaceProxy.batch`.
  - The *definition* is equivalent. The *generating process* is not:
    - live draws from recovered configurations (invalid shots are repaired) and carries over only strings above
      the occupancy threshold (1e-4);
    - replay drops invalid shots and carries over every string of the chosen batch (carry_frac = 1).
  - The ratio therefore measures modelling error, not a definitional mismatch.
  - Re-check if either side's code changes.

### 4.2 Core-seconds and JCT
- **core_s(r)** is **allocated core-seconds**, not CPU consumption:
  - core_s(r) = Σ over t = 0..9 of `core_seconds`, where core_seconds = Σ over batches of threads_per_batch × (time
    the runtime collected the batch's result − time it submitted the batch);
  - it is the time cores were *reserved*, including worker/IPC overhead and collection latency;
  - it excludes prep_s, which runs in the runtime process outside the core slots.
  - Live: measured wall time × reserved cores. Replay: modeled (solve + overhead) × reserved cores. Same field,
    same definition.
  - Actual CPU consumption (getrusage CPU time) is **not recorded** on either side, and nothing here claims it.
  - Live batch_solve_s is the measured solve wall time inside the worker. With p = 1 pinned to one physical core it
    approximates busy CPU time, but that is an approximation, not a measurement.
- **JCT(r)** = t_end of iteration 9 − job arrival, on the runtime clock.
  - The live clock is `time.perf_counter`, so it does not count VM pauses.
  - JCT includes the modeled QPU service; both sides use QPUConfig(overhead 2.0 s, 0.2 ms/shot). Any JCT difference
    is therefore classical.
- **Equivalent conditions:**
  - Replay is configured like the live grid: one job alone, total_cores = 4, mem_budget 5000 MB, the same FixedPolicy
    (shots, b, K, p = 1, 10 iterations), seed 0 for replay noise.
  - Live runs had no concurrent experiment. Light analysis ran at nice 19 on cores 0–3, away from the pinned solver cores.
- **Live timing-quality flag:** a run is flagged if any batch solve deviates by more than 25% from that run's own
  log(solve_s) ~ log(dim) fit. Such deviations are possible during the host standby periods before standby was
  disabled. Flagged runs stay in the main result; a sensitivity result without them is reported next to it.
- Ratios: c(r) = core_s_R / core_s_L and j(r) = JCT_R / JCT_L.

### 4.3 Energy
- Gain is measured from each side's own iteration 0: G_X(r) = 1000·(E_X(r, 0) − E_X(r, 9)) mHa, using best_energy.
- **Gain error:** ΔG(r) = G_R(r) − G_L(r).
- **Level error:** ΔE0(r) = 1000·|E_R(r, 0) − E_L(r, 0)|.
- No reference energies are needed for these.

### 4.4 Cost ordering (Kendall τ)
- Within each geometry and fold, order the fold's validation cells (F1: 9 cells; F2: 18 cells) by:
  - **R-cost:** core_s(r) over the 10 iterations. This is energy-independent.
  - **R-target:** core-s to reach the relative target τ_g defined in `docs/PREREGISTRATION.md` (§2). Cells that
    never reach the target are tied at +∞. This one depends on the energy model.
    - **Deferred.** It is evaluated only after the pre-registration is approved and its ⟨D64⟩ target values are
      frozen and committed, using exactly that definition.
    - No substitute target or metric is used in the meantime.
- Use Kendall τ-b (handles ties), live order vs replay order.
- **Report:**
  - τ per geometry;
  - "overall" = per-geometry concordant and discordant pair counts summed (pairs never span geometries);
  - **every discordant pair**, with both live and both replay costs, and whether the live costs differ by more than
    10% (a material disagreement) or not (near-tie).

## 5. Acceptance criteria (fixed now; not to be changed after results are seen)
Every criterion is evaluated in F1 and in F2 separately, and per geometry.

| id | Group | Criterion |
|---|---|---|
| C1 | cost | median over runs of ρ(r, t) ∈ [0.90, 1.10] for every t; every ρ(r, t) ∈ [0.80, 1.20]; no replay iteration missing |
| C2 | cost | median c(r) and median j(r) ∈ [0.85, 1.15] per (b, K) cell group; every c(r), j(r) ∈ [0.70, 1.30] |
| C3 | cost | R-cost Kendall τ-b ≥ 0.70 per geometry |
| E1 | energy | median \|ΔG\| ≤ 2.0 mHa and median ΔE0 ≤ 2.0 mHa per geometry. The share of runs with \|ΔG\| > 5 mHa is reported. |
| E2 | energy | R-target Kendall τ-b ≥ 0.70 per geometry. **DEFERRED** until the pre-registration target is approved and frozen. Until then E2 is "not evaluated" (neither pass nor fail). |

- A failure is reported as a failure, with the measured value.
- Thresholds are not relaxed, re-defined or re-scoped after results are seen. Any later deviation is written
  down as a deviation, with date and reason.
- Recalibration iterations are allowed only on calibration data. Each attempt evaluated on validation data is
  reported, including the failed ones.

## 6. Outcomes (exactly one applies; per geometry where they differ)
| Outcome | Condition | Permitted use of replay |
|---|---|---|
| **A: cost and energy validated** | C1–C3 and E1–E2 pass | Cost and accuracy estimates for fixed configurations within L2 scope (these pools, seed 11 style). Still not for adaptive policies or unseen pools until L3. |
| **B: cost validated, energy not** | C1–C3 pass, E1 or E2 fails | **Cost-only:** resource use of given action sequences. Accuracy only from live runs. |
| **C: neither** | any of C1–C3 fails | **Exploratory only:** debugging and qualitative behaviour; no quantitative claims |

- **Per fold.** The outcome is determined separately for F1 and F2.
  - If F1 gives A or B and F2 gives a lower outcome, the F1 outcome holds **within the calibrated b range only**
    (interpolation). Extrapolation in b is reported as not validated.
- **Per geometry.** The outcome can differ by geometry (for example A at 1.00 Å, B at 2.00 Å). It is reported per
  geometry and fold, never as one overall label.
- **While E2 is deferred:** outcome A cannot be declared. The best available is "C1–C3 and E1 pass; E2 pending".
- Moving from L2 to L3 use needs Jai's approval.

## 7. Corrections to try (Dev B decides how)
1. **Cost** (needs `profile_kp.csv`). Note that fixing strings (item 2) is probably the larger part of the cost fix.
   - refit α, s and memory per fold;
   - model K-concurrency contention, which the profile measures at K = 1, 2, 4;
   - overhead and prep already come from telemetry in recorded mode. Make sure the per-fold calibration uses only
     that fold's calibration runs.
2. **Subspace growth:**
   - recovery re-randomizes every iteration and keeps adding strings, and the proxy omits it;
   - options: model recovery in SimPool, or an empirical per-iteration growth factor by (geometry, b) fitted on
     calibration data.
3. **Energy:**
   - not a function of dim alone; at 2.00 Å one determinant is worth about 19 mHa at equal size;
   - options: trace-driven changes from *other* cells (§2), or a per-geometry model with explicit jump
     uncertainty;
   - either way, document that key-determinant jumps cannot be predicted.

## 8. Division of work
- **Dev A:**
  - the validated 81-run dataset, `profile_kp.csv` (after the grid), and the validation script `replay_validate.py`,
    to be extended to §4 (folds, τ-b, discordant pairs, timing flag);
  - telemetry instrumentation later, which makes recovery growth directly measurable.
- **Dev B:** the simulator and model corrections, and running the §5 evaluation.
- **Both:** nothing goes to main without verification. Policy work stays on hold.
