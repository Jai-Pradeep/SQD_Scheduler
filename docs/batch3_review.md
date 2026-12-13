# Dev B, batch 3: tuning, held-out comparison, headroom and ablation (review notes)

- **Code:** Tejas, `feat/policy-models-b3` at `92c10cb`, based on `main` at `f7a7f7f`.
- **Review fixes:** Jai (with Claude Code), branch `feat/policy-models-b3-fixes`, made from `92c10cb` on 2026-12-13.
  This note is the revised version: corrections are listed in section 8.
- **Merge status:** push-only, nothing merged into `main`. The branch runs no tuning and no held-out experiments,
  contains no `frozen_params.json`, and ranks no policies.

> **Read this first: hypothesis H is NOT answered, and the evaluation pipeline is not yet usable for an answer.**
>
> The code for every step exists. The tuning sweep and the held-out run were **not** run. Five things block a
> meaningful run:
> 1. There is no 16-orbital `profile_kp.csv`, so there is no cost model to tune with.
> 2. There is **no telemetry for the held-out geometries**.
> 3. Replay has **not passed** the validation in `docs/replay_calibration_plan.md`, and it has known biases
>    (section 4).
> 4. The selection rule's accuracy target cannot be met by any live run (section 5, M1).
> 5. Much of the tuning grids lies outside the recorded telemetry (section 5, M3).
>
> `frozen_params.json` was deliberately not written.

---

## 1. What was built

| File | What it does |
|---|---|
| `scripts/sweep.py` | Grids for each policy: fixed 432, goodput 648, pollux 576, and cpu_adaptive 9 (built on tuned fixed). Also:<br>• a parallel replay runner (`multiprocessing`, one JSON line per policy × point × seed);<br>• the selection rule and frozen-params writer;<br>• a held-out runner with an oracle grid and ablations;<br>• a report writer.<br>Options: `--phase tune / heldout / report`, `--dry-run` |
| `qcs/eval/stats.py` | `bootstrap_ci` (percentile; +inf means "not reached" and is kept), `paired_ratio_ci`, `fmt_ci` |
| `qcs/eval/records.py` | Compact per-run record (totals, per-job errors and costs, progress curve) and cost-at-target helpers |
| `qcs/eval/oracle.py` | Per-job best fixed grid point, chosen using references. Headroom = (tuned − oracle)/tuned, with a seed bootstrap |
| `qcs/eval/report.py` | Held-out tables: headroom, results, paired ratios, ablation, λ sensitivity |
| `qcs/eval/replay_validation.py` | Replay vs live, leave-one-run-out. **Canonical replay-validation module** (section 6) |
| `qcs/eval/metrics.py`, `curves.py` | In-memory variants (`evaluate_summary`, `job_curves_from`, `run_point_from`), so sweeps need no run dirs. `run_point` also returns `makespan_s` |
| `qcs/policies/goodput.py` | Ablation switches `use_novelty`, `use_batch_value`, `use_stop_rule`, plus `shots_per_iteration` for the no-novelty schedule. Defaults give the full policy, with unchanged behaviour |
| `scripts/plots.py` | Labels from each run's `config.json`; `--frozen` orders the legend. `equal` with several seeds per label draws median bars with 95% CI whiskers and marks misses |
| `tests/test_sweep.py` | Covers:<br>• a tiny sweep (2 points × 2 seeds);<br>• the selection rule (cheapest qualifying point, λ, fallback, failed replays);<br>• the held-out guards;<br>• refusal of synthetic energy in real runs;<br>• bootstrap, paired ratio, oracle and headroom on known answers;<br>• each ablation switch;<br>• coverage refusals (added by the review) |
| *review:* `qcs/sim/energy.py`, `qcs/sim/replay.py` | Energy-coverage safeguard (section 2) |
| *review:* `tests/test_replay.py` | 6 tests for the safeguard, plus a smoke test of `replay_validation` |

There are no result documents on this branch. `docs/results/replay_validation.md` and
`docs/results/replay_comparison.md` were listed in an earlier version of this note but were never committed.

Not touched: Dev A's files (`fixed.py`, runtime, configs), `qcs/types.py`, `split.json`, `data/`.

## 2. Guards in the code

`scripts/sweep.py`:
- **`--phase heldout` exits** if:
  - `frozen_params.json` is missing;
  - it came from a dry run;
  - the energy source or cost model differs from the tuning one;
  - a held-out run is already recorded in it. `--rerun-reason` overrides this, and the reason is recorded next to
    the run.
- **Real runs (no `--dry-run`) refuse:**
  - synthetic energy;
  - a missing 16-orbital cost model;
  - missing telemetry;
  - any workload pool without recorded telemetry.
- **`--dry-run` writes only under `results/`** (gitignored).
- **`frozen_params.json` records:** the winners, grid sizes, λ, both seed lists, the selection rule text, the commit
  hash (plus a dirty flag) and the sweep timestamp. The held-out run appends itself to it.
- **A failed replay** is stored as a record with its error. It counts as missing every target and is listed in the
  report.

**Energy-coverage guard (added by the review).**
- **Where replay energies come from.** Recorded energies come from a non-increasing curve E(d) per pool, fitted on
  the recorded batches. Before this change, `RecordedCurve.mean` held the curve flat outside the recorded range of d
  with no warning:
  - **below the smallest recorded subspace** the hold is **optimistic**: a smaller subspace gets the energy of the
    smallest recorded one;
  - **above the largest** it is **pessimistic**: no credit for larger subspaces.
- **What the guard does now:**
  - `RecordedCurve.coverage(d)` classifies each batch as below, in or above the range;
  - `ReplayConfig.uncovered = "refuse"` (the default) makes replay raise `EnergyCoverageError` for any batch
    outside the range;
  - `uncovered = "flag"` runs anyway, tags each iteration line with `energy_coverage`, and counts
    `batches_below_coverage` / `batches_above_coverage` per job in the summary.
- **Where each mode is used:**
  - the sweep uses the default, and counts refused grid points separately (`n_coverage_refused_points`). A refused
    point cannot qualify, and a refused replay is never scored;
  - `replay_validation` uses `"flag"` and reports the counts per job, because refusing would silently drop whichever
    left-out run sits at the edge of the range.
- **Limits of the guard:**
  - it does not extrapolate, and it does not add a tolerance margin (section 7);
  - inside the range, energies are still interpolated on a curve pooled over every recorded run of the pool, which
    is its own fidelity question (section 4).

## 3. How it was checked

**Tests.** These were run by the reviewer, in WSL with the project venv and `PYTHONPATH` set to the checkout.
`qcs` was confirmed to be imported from the checkout. The `heavy` real-solve test was not run.

| Check | Result |
|---|---|
| Tejas's commit `92c10cb`, `pytest tests/test_sweep.py` | 17 passed, 6.1 s |
| Tejas's commit `92c10cb`, `pytest -q` (whole suite) | 88 passed, 1 deselected (`heavy`), 28.0 s |
| Review branch (uncommitted fixes on `92c10cb`), whole suite | 96 passed, 1 deselected (`heavy`), 27.7 s. That is 88 existing tests plus 8 new: 7 for the coverage guard and 1 smoke test of `replay_validation` |
| `qcs/eval/replay_validation.py` | Had **no tests** on `92c10cb`: nothing imported it. The new smoke test runs it on the sto6g fixture against its own telemetry. That checks mechanics only, not fidelity. Writing it exposed two things: a syntax error introduced during the review and fixed before this run, and the fact that even an in-sample replay put one batch outside the recorded range |

**Full-size dry run of `--phase tune`.** **Not run, by agreement**: no tuning on this branch.
- Tejas reports an earlier partial run (2,773 of about 8,300 replays, 0 failed) that was stopped before this agreement.
- It is not reproduced here, its records are not committed, and it is **not evidence** about any policy.

**Replay vs live.**
- *Tejas's run.* Tejas ran `replay_validation` locally on the 24-run snapshot. The output document was not
  committed, so its numbers cannot be checked from this branch.
- *Independent measurement.* `docs/replay_calibration_plan.md` §1 (branch `feat/runtime-replay-validation`) has
  one, made with Jai's v0 script on 74 runs.

**Coverage diagnostic (review, mechanics only, nothing selected or ranked).**
- *Setup:* fixed-policy replays at the corners of the fixed grid, on main3 with the tuning pools, 2 replay seeds.
- *Telemetry ranges:*
  - with the 24 committed runs, recorded d ranges are 1.00 Å [27,889, 143,641], 1.30 Å [22,201, 152,881],
    2.00 Å [24,336, 100,489];
  - with all 81 grid_v1 runs (complete, not yet committed), the upper ends rise to 293,764 / 446,224 / 152,881.
- *Results:*
  - **10k initial shots** (one third of the fixed grid; half of goodput's): no live run used fewer than 20k shots, so
    replays starting at 10k with no added shots produced subspaces below the range in every iteration, at every b.
    This was 32 of 48 batches at b = 1000 and 2000 with K = 1.
  - **b = 250**, which no live run used: below the range at every shot level.
  - **b = 500:** below the range at iteration 0 at 40k shots.
  - **The 81-run telemetry** removes every above-range case, but no below-range case.
  - **Without the guard** all of these would have been scored with optimistic energies.

## 4. Findings

1. **Replay disagrees with live, in ways that depend on K and on shots.** The fixes need a decision (section 7).
   Two sets of measurements show it:
   - *Independent (`docs/replay_calibration_plan.md` §1; 74 runs, v0 script, no reference energies):*
     - by the last iteration, replay has 0.77 / 0.75 / 0.67 of live's strings per batch (1.00 / 1.30 / 2.00 Å);
     - replay's energy gain from iteration 0 is too small by 1.9 / 3.1 / 12.7 mHa (median);
     - replay core-seconds are 0.91× live at b = 500, K = 1, falling to 0.54× at b = 2000, K = 4.
   - *Reported by Tejas (24 runs, document not committed):*
     - extra batches get no energy credit in replay. On N2_1.30 at 50k shots, live K = 1/2/4 reach
       11.5/10.5/8.5 mHa; replay reaches 12.7/12.8/12.8 mHa;
     - concurrent batches are cheaper in replay (no contention term).
   - *What this means:*
     - the string shortfall biases replay **toward shot-hungry** settings;
     - the missing batch credit biases it **against batch-heavy** settings, including goodput's batch component;
     - the missing contention term biases it **toward batch-heavy** settings on cost;
     - the net direction of a replay ranking today is unknown.
2. **No live run reaches chemical accuracy (1.6 mHa).**
   - Tejas: the best of the 24 committed runs is 8.5 mHa.
   - Jai, on 64 of the 81 grid runs (D64): the best are 7.9 / 7.4 / 26.7 mHa at 1.00 / 1.30 / 2.00 Å. The other 17
     runs have deliberately not been examined for errors, pending the pre-registration.
   - Consequence for the current selection rule: see section 5, M1.
3. **First-iteration warm-up is small at 16 orbitals** (Tejas): about 0.4–1.4 s, against 5–13 s solves. No
   `first_iteration_extra_s` was added.
4. **The `fixed.py` edge cases are fixed** by Dev A (`9a8ba0c`), and their tests pass.
5. **Telemetry coverage:**
   - committed telemetry: b = 500 only, d up to 153k, tuning pools only;
   - the full 81-run grid (b = 500/1000/2000, up to 100k shots) is complete but not yet committed;
   - no telemetry exists below 20k shots, at b = 250, or for the held-out geometries.

   The coverage guard (section 2) now makes these gaps visible instead of scoring them.
6. **Dry-run mechanics** (synthetic energy only; this says nothing about policies): see section 3.

**Evidence type.**
- *Real (recorded live telemetry):* findings 1 to 5. Of these, the 81-run and D64 statements come from data not yet
  committed.
- *Synthetic:* the dry run and the sweep tests.
- No result here compares or ranks policies.

## 5. Methodological limitations (from the review)

**M1. The selection rule cannot select by cost with today's data.**
- **How the rule works.** A grid point qualifies only if the median final error of every tuning job is
  ≤ 1.6 mHa. If none qualifies, the "winner" is the lowest median mean error, and cost is ignored.
- **Why that fails now.** No live run comes within 4× of 1.6 mHa, so every policy would reach that fallback.
  - Tuned fixed would then become the most expensive, most accurate corner of its grid.
  - "Goodput is cheaper than tuned fixed" would follow almost automatically.
  - The fallback is flagged in the output, but it still writes a winner that `--phase heldout` would use.
- **Status.** Not changed: the target and the rule are research decisions (section 7).
- **Recommendation.** Adopt the pre-registration's relative per-geometry targets, which do not depend on reaching
  chemical accuracy. Then replace the fallback by "undefined": no winner, and held-out refuses.

**M2. Replay validation here is close to in-sample.**
- Leave-one-run-out removes only the run itself.
- The pool's energy curve is still fitted on its sibling runs: same pool, same shot prefix, same job seed,
  neighbouring settings.
- The agreed plan uses b-folds instead (F1: calibrate on b = 500/2000, validate on 1000; F2: the reverse). They are
  **not implemented** (section 6).
- The module's docstring and output now state this.

**M3. The grids reach where no telemetry exists.**
- Replays below 20k shots, or at b = 250, have no recorded energy (section 3).
- These points are now refused, not scored. A large part of each grid will therefore be "not evaluable" until the
  grid is restricted or new telemetry exists (decision, section 7).

**M4. The confidence intervals are over replay seeds only.**
- Tuning seeds 0–4 and held-out seeds 100–109 vary only replay randomness. The pools and telemetry are the same
  seed-11 data.
- The CIs measure simulator noise, not experimental variability. Every CI printed by `report.py` must be read as
  "over replay seeds".

**M5. The held-out split does not match the pre-registration.**
- `split.json` lists 0.90, 1.10 and 1.60 Å as held-out, and the sweep uses all three. The draft pre-registration
  keeps 0.90 Å untouched, in reserve.
- No held-out telemetry exists at all yet.

**M6. The equal-error target is set by the worst policy.**
- Per seed and job, the target is the worst final error among the compared policies. A policy that stops early at a
  high error therefore sets an easy target for everyone.
- The pre-registration uses fixed relative targets instead.

**M7. The `use_batch_value=False` ablation is partial.**
- On iteration 0 the batch-value rule still chooses K, exactly as in the full policy; the switch only removes it
  afterwards.
- The docstring said otherwise, and is corrected.
- The ablation measures "no batch value after iteration 0".

**M8. Adaptive policies cannot be validated by replay at all.**
- Their mid-run action sequences have no recorded trajectory (plan §2, level L3).
- Any replay result for goodput, pollux or cpu_adaptive is at best exploratory until live runs of that policy exist.

## 6. Replay validation: canonical tool and what the b-folds need

**Canonical tool.**
- `qcs/eval/replay_validation.py` (this branch) is the canonical replay-validation module (agreed 2026-12-13).
- Jai's `scripts/replay_validate.py` (v0) is on `origin/feat/runtime-replay-validation` at `d513b79`, next to
  `docs/replay_calibration_plan.md`. It is for cross-checking only, and will be retired once this module implements
  the plan.

**To implement the plan's §3–§6 in this module** (not done; the folds and thresholds are fixed by the plan and are
not to be changed):
1. **Folds from run configs.** Assign each run to a fold from the `samples_per_batch` in its config, not from
   directory names.
   - F1: calibrate on b ∈ {500, 2000} (54 runs), validate on b = 1000 (27 runs).
   - F2: the reverse.
   - Needs all 81 runs committed.
2. **Telemetry restricted to the fold.** Each validated run is replayed with telemetry from the fold's
   *calibration* runs of the same pool only. Today it uses every other run of the pool.
3. **Cost model restricted to the fold.** Fit it on `profile_kp.csv` rows with the fold's calibration b only
   (b = 250 rows may be used in both). This needs `profile_kp.csv`, and `fit_models.py` filtering by b. Until then,
   C2 can only be computed with the legacy 12-orbital model, labelled as such.
4. **Equivalent conditions** (plan §4.2): one job alone, 4 cores, 5000 MB, the same fixed policy with p = 1 and
   10 iterations, replay seed 0. Today: 5 seeds, median.
5. **Metrics** (plan §4):
   - ρ(r, t) at every t = 0..9 (today: first and last only). A missing replay iteration counts as a failure;
   - c(r) and j(r) per (b, K) cell group;
   - R-cost Kendall τ-b per geometry, listing every discordant pair and whether it is a >10% live difference;
   - ΔG and ΔE0, which need no reference energies. Today the module compares final error vs FCI;
   - E2: "not evaluated" until the pre-registration target is frozen.
6. **Live timing-quality flag:** batches more than 25% off the run's own log(solve) ~ log(d) fit. Report a
   sensitivity result without the flagged runs.
7. **Outcome A/B/C per fold and per geometry, never pooled.** "A" cannot be declared while E2 is pending.
8. **Coverage under F2.** F2 is an extrapolation test, so b = 500 batches will often fall below the b = 1000 range
   and b = 2000 batches above it. The plan does not say whether a flagged batch counts as a failure (section 7).

## 7. Decisions needed (Jai's approval; nothing here is changed without it)

1. **Selection target and fallback (M1):**
   - **(a)** pre-registration relative targets (frac 0.75, then 0.5, then "undefined"); or
   - **(b)** keep 1.6 mHa, and accept "undefined" for every policy today; or
   - **(c)** keep the current fallback (the review advises against it).
2. **Held-out geometries (M5):** use 1.10 and 1.60 Å only, keeping 0.90 Å in reserve, or change the
   pre-registration.
3. **Coverage policy (M3):**
   - restrict the grids to recorded conditions (≥ 20k shots, b ≥ 500); or
   - collect telemetry for them; or
   - allow a stated tolerance margin.

   Also: whether a flagged batch fails a validation run in F2.
4. **Equal-error target (M6):** the pre-registration's fixed relative targets, or the worst-policy target.
5. **Tejas's open items, still open:**
   - stopping rule 2 with patience (PROBLEM.md §5 is shared);
   - the QPU λ term in goodput's shot rule;
   - which replay corrections to try first (recovery-aware subspace proxy, a K term in the energy model, a
     contention factor), on calibration data only.
6. **Data:**
   - commit the 81-run dataset;
   - run `profile_kp`;
   - held-out telemetry (needs approval);
   - further live seeds (needs approval).

## 8. Remaining steps (all blocked on section 7 and on replay passing validation)

1. Commit the 81-run dataset; run `profile_kp.csv`; refit the 16-orbital cost model (per fold for validation).
2. Implement section 6 in `qcs/eval/replay_validation.py`; run F1 and F2; report the outcomes per fold and geometry.
3. Only with outcome A or B in the relevant scope, and Jai's approval:
   - change the selection rule per decision 1;
   - run `--phase tune`, then `--phase heldout` once.
4. Live confirmation of any adaptive policy (M8).

**Corrections made to this note by the review (2026-12-13):**
- the branch name (was `feat/policy-batch3`);
- the canonical tool and the location of `replay_validate.py`;
- removed the "88 passed" claim that had been run against another checkout's venv, and replaced it with verified
  runs;
- removed references to two uncommitted result documents;
- marked every number that cannot be reproduced from this branch;
- added sections 5–7 and the coverage guard;
- removed the obsolete suggested-commits list.
