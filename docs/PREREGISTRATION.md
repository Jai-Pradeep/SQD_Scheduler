# UNAPPROVED DRAFT — Pre-registration: resource-efficiency policies for SQD jobs (phase 2)

**This is not an approved protocol. It governed no experiment or analysis in this repository.**

> **STATUS: UNAPPROVED DRAFT. Committed 2026-12-13 only to preserve it.**
> - It is **not approved**, it is **not** a prospective registration, and none of its values are frozen:
>   `docs/prereg/frozen_values.json` does not exist.
> - It **did not govern** grid_v1. The grid was designed and launched (2026-12-12) before this note was written
>   (2026-12-13, while run 65 of 81 was running).
> - **Decision of 2026-12-13:** the primary descriptive analysis of grid_v1 uses **all 81 runs**.
>   - The D17 rule in §0 below (no errors computed for D17 before a freeze) is therefore not being followed.
>   - If this draft is ever adopted, that has to be recorded in §12 as a deviation, with the date and reason.
> - `docs/prereg/D64_manifest.sha256` only records the file hashes of the first 64 runs. Its presence implies no
>   approval.
> - The text below is unchanged from the draft.

Original status line, as drafted: **DRAFT, awaiting approval. Not committed.** Written 2026-12-13, while grid_v1 run 65 of 81 was running.
Scope: methodology only. No policy, instrumentation or experiment is implemented by this note.

Labels: [measured] classical time, energies, dims; [modeled] QPU time; [derived] computed from those
(errors vs FCI read only in `qcs/eval/`); [offline] replay or rebuild without SQD solves.

## 0. Data freeze and disclosures
- **D64** is the selection and calibration data set: the first 64 completed grid_v1 runs (seed 11,
  tuning geometries 1.00 / 1.30 / 2.00 Å).
  - It is fixed by `docs/prereg/D64_manifest.sha256`: 192 file hashes; the manifest's own sha256 is
    `5f461a38aebac1c02ad6ef50f04f95c37192afec9327090d8bb00616a5252cbe`.
- **D17** is the remaining 17 grid_v1 runs: all b=2000 at 50k or 100k shots.
  - D17 is **not used** for any target, selection, threshold or constant in this note.
  - After freezing, D17 is used only to (a) describe the complete grid, and (b) a deviation report:
    "what S\* would have been on all 81 runs". That report never replaces S\*.
- **Frozen values.** Every numeric value below marked ⟨D64⟩ is computed by one script, written after
  approval. The script:
  1. verifies the D64 hashes and refuses to run on any other run directory;
  2. writes `docs/prereg/frozen_values.json`.

  That file is committed together with this note **before** anyone computes errors for D17.
- Constants marked ⟨a priori⟩ are fixed here by judgement, not fitted. See the disclosures below.
- **Disclosures.**
  - (i) The author of this note has seen preliminary analyses of 54 and 64 runs: relative-target
    headroom, failure of the earlier stopping rule, batch spreads, and duplicate batches (F1).
    Target types and candidate grids were therefore chosen with that knowledge. There is no blinding.
  - (ii) Raw best energies (not errors) of D17 run `N2_1.30_s50000_b2000_K1` were visible in the log:
    iterations 0–7 of the interrupted attempt, 0–4 of the rerun. No reference was applied to them.
  - (iii) A progress check also showed one D17 summary line, for N2_1.00_s50000_b2000_K2: 10
    iterations, 488 core-s. That is cost only; no energy or error.
- **Deviations** from this note, if any, are added to §12 with date and reason. They are never made
  silently.

## 1. Notation
- **Run:** r = (geometry g, shots s, samples_per_batch b, batches K, pool, job seed).
- **Solve count:** after solve t = 1..10 the run has:
  - best energy E_t [measured, observable];
  - cumulative core-seconds C_t [measured];
  - QPU-s Q(s) [modeled];
  - error err_t = 1000·(E_t − E_ref) mHa [derived, evaluation only].
- **Per-iteration quantities:** dim d_t = max batch dim; core-seconds c_t; batch spread
  sp_t = 1000·(max − min batch energy) mHa.
- **Fixed configuration:** c = (s, b, K, T), meaning run to T solves and return E_T.
- **Cell:** the triple (s, b, K).

## 2. Selection of S\* and its runner-up (configuration selection, D64 only)
1. **Candidates.** Cells with a completed D64 run for all three tuning geometries (21 cells:
   b ∈ {500, 1000} × s ∈ {20k, 50k, 100k} × K ∈ {1, 2, 4}, plus b=2000 × 20k × K ∈ {1, 2, 4}),
   each with T ∈ {1..10}. That gives 210 candidates.
   - b=2000 at 50k/100k cannot be selected, by construction.
2. **Relative target per geometry** ⟨D64⟩.
   - Definitions: best_g = min err over all D64 points of g (all cells, all t); m1_g = median err at
     t=1 over the D64 runs of g.
   - **Primary target** "frac 0.75": τ_g = best_g + 0.25·(m1_g − best_g). It requires 75% of the
     typical first-solve-to-best improvement.
   - **Secondary target** "frac 0.5": τ_g = best_g + 0.5·(m1_g − best_g). Reported, never used for
     selection unless the fallback in step 3 fires.
3. **Feasibility.** Candidate c is feasible if err_T(g, c) ≤ τ_g for all three g.
   - Fallback order, fixed now: if no candidate is feasible at frac 0.75, use frac 0.5. If none is
     feasible at frac 0.5, S\* is "undefined" and is reported as such; no further relaxation.
4. **Objective.** Minimize total measured core-seconds Σ_g C_T(g, c).
   - QPU-s is [modeled] and reported, but not part of the objective.
5. **Ties** ⟨a priori⟩. Every feasible candidate within 5% of the minimum objective counts as tied.
   Among tied candidates, pick lexicographically by:
   1. fewer shots;
   2. lower K;
   3. lower T;
   4. lower b.
6. **Runner-up (RU).** Apply steps 3–5 after removing every candidate in S\*'s cell. So RU is in a
   different cell.
7. **Reported, never used to change S\*:**
   - leave-one-geometry-out selections;
   - max relative regret per geometry against the offline per-geometry oracle. The oracle is
     reference-informed and not implementable; it is never presented as a policy.

## 3. Baselines
| id | definition |
|---|---|
| B-S\* | S\* = (s\*, b\*, K\*, T\*) |
| B-RU | runner-up |
| B-tut | tutorial default: (100k, 1000, 2), read at T=5 and at T=10 |
| B-K1 | (100k, 1000, 1), read at T=5 and T=10. A fixed-configuration probe of P1b's premise |

- If S\* or RU falls in a tutorial cell, the replication still uses four distinct cells: the next-ranked
  candidate in a new cell (by §2 steps 3–5) fills the slot.
- Every policy comparison is **paired**: the same geometry, pool and job seed in both arms.

## 4. P1a: skip exact duplicate batches (runtime change, Dev A)
- **Definition.**
  - At prep time, after truncation and sort, hash each batch's (sorted α, sorted β) strings.
  - Batches with equal hashes are solved once, and the result is copied to the duplicates.
  - All K subsamples are still drawn, so the RNG stream is unchanged.
  - No threshold, so nothing to tune.
- **Hypotheses.**
  - H1a-exact: energies, dims, chosen occupancies and carryover are bit-identical to the
    non-deduplicated run.
  - H1a-cost: the core-s saving equals the summed solve core-s of the duplicate batches.
- **Evaluation.**
  - (i) Exactness: 6 live paired runs, one per tuning geometry:
    - (20k, 1000, 4), which was 100% duplicated at 1.00 and 2.00 Å in D64;
    - the S\* cell, if K\* > 1 (otherwise the B-tut cell).
    Compare iteration by iteration.
  - (ii) Saving: offline, from instrumented replication runs (§9): the duplicate-batch core-s share per
    cell × geometry × replicate.
- **Outcomes.**
  - Success: H1a-exact holds in 100% of compared iterations.
  - Failure: any mismatch. That means a bug or nondeterminism, which is investigated and reported.
  - The saving is reported descriptively. It is called "material" only if it is ≥ 5% of core-s
    ⟨a priori⟩ in the S\* cell.
  - Stated in advance: if K\* = 1, P1a saves nothing on S\*. Its value is then limited to users who
    run K > 1.

## 5. P2: cap b at the distinct-configuration count (diagnostic)
- **Definition.**
  - D_t = number of distinct valid configurations after recovery at iteration t, computed at prep.
  - Effective b_t = min(b, D_t). The flag "saturated" means D_t ≤ b.
  - Excluded: any variant with b < D_t. That trades accuracy for cost, and is just a smaller fixed b,
    which §2 already covers.
- **Hypotheses.**
  - H2-noop: when saturated, the batches equal the batches for any b′ ≥ D_t. So P2 changes neither
    energy nor cost.
  - H2-predict: "saturated" predicts "all K batches identical", with precision = recall = 1.
- **Evaluation.** Prep-only runs, no solves:
  - on the new pools, for every cell, at iteration 0 (exact);
  - for later iterations, from the instrumented runs (needs logged D_t and batch hashes).
- **Expected result, stated now:** cost saving ≈ 0 for K=1. P2 is reported as a diagnostic
  ("b above saturation is a no-op; more shots is the lever") and is **not** counted as a resource
  saving.
- **Outcomes.**
  - Success: H2-predict holds exactly.
  - Failure: any counterexample, which would mean our understanding of `subsample` is wrong.

## 6. P3: stop on low predicted gain per core-second (policy, Dev B)
- **Observables at the decision before solve t+1 (t ≥ 1):** E_1..E_t, d_1..d_t, c_1..c_t, and
  d_{t+1}. d_{t+1} comes from prep of iteration t+1, which runs before the decision; its prep_s is
  charged to the policy.
- **Gain per log-dim:** σ_j = 1000·(E_{j−1} − E_j) / ln(d_j / d_{j−1}) for j ≥ 2. If d_j ≤ d_{j−1},
  σ_j is undefined.
- **Predicted gain (mHa):** ĝ = max(σ_t, σ_{t−1}) · max(ln(d_{t+1}/d_t), 0). This uses whichever
  slope is defined, and the max is deliberately optimistic. If neither slope is defined, the job does
  not stop.
- **Predicted cost (core-s):** ĉ = c_t · (d_{t+1}/d_t)^α.
  - α ⟨D64⟩ is the OLS slope of ln(c_j / K) on ln d_j over D64 iterations, with one intercept per run.
  - It uses measured times only, no reference.
- **Ratio:** ρ_{t+1} = ĝ / ĉ, in mHa per core-s.
- **Stop rule.** Do not solve t+1 and return E_t, if all of the following hold:
  1. t ≥ T_min = 3 ⟨a priori⟩;
  2. ρ < ε at this decision and at the previous one (patience 2) ⟨a priori⟩;
  3. the last observed gain 1000·(E_{t−1} − E_t) < G_guard = 2.0 mHa ⟨a priori⟩.

  Always stop at T_max = 10.
- **ε** ⟨D64⟩.
  - Candidates: {1e-4, 3e-4, 1e-3, 3e-3, 1e-2} mHa/core-s.
  - Replay on every D64 run. Replay is exact because stopping does not change earlier iterations.
  - Forgone gain F = 1000·(E_stop − E_10), observable with no reference.
  - ε\* = the largest candidate such that, **for every geometry**, median F ≤ 0.5 mHa and 90th
    percentile F ≤ 2.0 mHa ⟨a priori limits⟩.
  - If no candidate qualifies, P3 is declared non-viable at registration. It is then evaluated only
    descriptively, at the smallest ε.
  - If ε\* lands on an edge of the candidate set, that is reported. The set is not extended.
- **Rare high-value determinants.** The predictor extrapolates smooth dim-driven gains. It **cannot**
  foresee a key-string jump, such as the ~19 mHa string-227 effect at 2.00 Å. So the evaluation reports
  separately:
  - the base rate in D64 of any single-iteration gain ≥ 5 mHa ⟨a priori⟩ after t = 3;
  - per evaluated run, whether such a jump happened after P3's stop point but before T=10 (a "missed
    jump"), with its size.

  Jumps beyond T=10 cannot be observed and are a stated limitation.
- **Evaluation.** All offline and exact, on replication trajectories (§9):
  - (a) P3 on cell X vs the same cell at T=10: core-s saved, F;
  - (b) **P3 on S\*'s cell (T_max = 10) vs B-S\* at T\***. This is the key test: P3 must beat a tuned
    fixed T, not only T=10;
  - (c) P3 on the B-tut cell vs B-tut at T=5 and at T=10.

## 7. P1b: shrink K to 1 on low batch spread (policy, Dev B)
- **Definition.**
  - Start with K_0 ∈ {2, 4}. After each solve t ≥ 1, if sp_t < τ, use one batch for every later
    iteration. The switch is irreversible.
  - To keep the RNG stream equal to the fixed-K_0 arm, all K_0 subsamples are still drawn and only
    batch 0 is solved.
- **τ** ⟨D64⟩.
  - Candidates: {0.1, 0.3, 1.0, 3.0} mHa.
  - Proxy: over D64 K>1 iterations t with sp_t < τ, the next spread sp_{t+1} ≤ 0.5 mHa in ≥ 90% of
    cases, separately for every geometry. τ\* is the largest candidate that satisfies this.
  - Iterations whose batches are exact duplicates (spread exactly 0, the P1a case) are excluded from
    the calibration.
  - Assumption (stated, untested): the selection gain lost at t+1 is ≤ sp_{t+1}, and later path
    dependence is ignored.
- **Evaluation.** Live runs only, because the trajectory changes; these need separate approval.
  - Arms on the same pool and seed: P1b(K_0) vs fixed K_0 vs fixed K=1.
  - Cell: B-tut (100k, 1000, 2). Also S\*'s cell if K\* > 1.
  - Fixed arms come from §9; P1b arms add 9 runs per cell.
  - Attribution: report the share of P1b's saving that falls in iterations that were exact duplicates.
    P1a would get those for free.

## 8. Metrics, non-inferiority and outcome classes
- **Per pair** (geometry g, replicate r):
  - Δerr = err_policy − err_baseline, at each arm's returned point;
  - Δcost = (C_policy − C_baseline) / C_baseline.

  Wall time, peak memory and QPU-s [modeled] are reported alongside.
- **Cost to target:** C at the first t with err_t ≤ τ_g. If τ_g is never reached by T=10, the result
  is "not reached". It is censored, never imputed.
- **Non-inferiority margin** M = 1.0 mHa ⟨a priori⟩.
  - P1a and P3 are same-trajectory, deterministic comparisons. They are non-inferior if Δerr ≤ M in
    all 9 pairs.
  - P1b is a live comparison. It is non-inferior if Δerr ≤ M in ≥ 8 of 9 pairs and no pair exceeds 2M.
- **Statistics.**
  - The three geometries are three conditions of **one** molecular system: same basis, active space,
    ansatz and pool construction. They are not independent systems.
  - Results are reported per geometry, as paired differences with median, range and all individual
    values. No pooled p-values.
  - Sign counts (e.g. "9/9 pairs") are descriptive consistency, not significance claims.
  - Seed variability is always shown next to every difference (§9).

| Outcome | Criterion (per comparison; all of P1a, P2, P3, P1b are kept separate) |
|---|---|
| **Success** | Non-inferior (above) **and** Δcost < 0 in 3/3 replicates for ≥ 2 of 3 geometries **and** median saving ≥ 10% ⟨a priori⟩. For P1b, also not worse than fixed K=1 on cost-at-target in ≥ 2 geometries, else "no value over K=1". |
| **Failure** | Non-inferiority violated, **or** median Δcost ≥ 0 |
| **Inconclusive** | Anything else: mixed signs, or a saving smaller than S\*'s replicate range of C at T\* |

P1a and P2 have their own exactness-based classes (§4, §5).

## 9. New-pool replication and variance decomposition
- **Replicate unit:** a new 200k-shot pool. Same LUCJ circuit (n_reps=1, CCSD init), p_flip = 0.01,
  same problem.
  - Pool seed for replicate r ∈ {1, 2, 3} = (existing pool seed of g) + 100000·r. Existing seeds:
    1.00 → 13345, 1.30 → 15345, 2.00 → 17345, 1.10 → 14345, 1.60 → 16345.
  - New pools are written to `data/n2_631g_fc/pools_rep/r{r}/`. Existing pools are never overwritten.
    Pool hashes are recorded.
  - Job seed for replicate r = 20 + r.
- **Runs.** 4 cells (S\*, RU, B-tut, B-K1) × 3 tuning geometries × 3 replicates = **36 runs**, all
  to T = 10 on the grid_v1 runtime settings.
- **Variance decomposition, +6 runs:** S\*'s cell on the *existing* pools with job seeds 21 and 22.
  With D64's seed-11 run, that gives 3 classical-only replicates per geometry.
  - Reported descriptively per geometry: classical range (job seed only), total range (new pool + job
    seed), and their difference.
  - No formal variance-component model with n = 3.
- **Run order:** a fixed interleaved list (replicate-major, cell-minor), written in the run config
  before launch.
- **Conditions:** runs go sequentially, on a machine with no other experiment running, behind the
  same preflight checks.
- **Selection vs evaluation:** selection and calibration use only D64. The 42 replication runs are used
  only for evaluation; nothing in §2, §6 or §7 is re-fitted on them.
- **Instrumentation dependency:** P1a cost and P2 later-iteration checks need batch hashes and D_t.
  If instrumentation is not in place, P1a is evaluated only from energy and string-count equality
  (weaker) and P2 only at iteration 0. This would be recorded as a deviation.

## 10. Held-out protocol (1.10 and 1.60 Å)
- **When:** run once, only after (a) frozen_values.json is committed, (b) the §9 analysis is written
  and committed, and (c) every policy definition is final.
- **What:** 2 geometries × 2 cells (S\*, B-tut) × 3 replicates (existing pool with job seed 31; new
  pools r = 1, 2) = **12 runs**, to T=10.
  - P3 and P1a are evaluated on them offline.
  - P1b gets 6 more runs, only if P1b was a success in §8 on the tuning replication.
- **No relative targets on held-out:** there is no grid to define them. Report err and C at each arm's
  returned point, Δerr against M, and absolute errors.
- **No re-tuning after viewing.** If a bug is found, the fix, the rerun and **both** results are reported.
- **N2_0.90**, also listed as held-out in split.json, is kept untouched in reserve for this phase.

## 11. Ownership
- Dev A: P1a and instrumentation, in runtime files.
- Dev B: P3 and P1b, which are policies in `qcs/policies/`. Dev B must review §6–§7 before implementing.
- `qcs/types.py` is unchanged.

## 12. Deviations
(none yet)
