# Next research phase: plan for review (nothing implemented)

Labels: [measured] [derived] [offline] [hypothesis]. Data: grid_v1, 64/81 runs, seed 11, tuning geometries only.

## 0. Two facts found while preparing this plan

**F1. Exact duplicate batches are common [derived from telemetry].**
- In 3,261 of 25,292 K>1 core-seconds (12.9%), the runtime re-solved a batch identical to one it had
  already solved. Batch energies are equal to <1e-9 mHa and string counts are equal.
- This happens in every K>1 iteration of: 1.00 Å and 2.00 Å at 20k shots with b ≥ 1000; 2.00 Å at
  50k shots with b=1000; and half the later iterations of 2.00 Å, 20k, b=500.
- Mechanism (library code): `subsample` draws without replacement. Once the number of *distinct
  post-recovery* configurations is ≤ b, every batch is the full set and all K batches are the same.
  - The raw count we log (`n_unique_bitstrings`) does not reveal this. Example: 1.00 Å, 20k shots has
    2,259 raw unique bitstrings, yet b=1000 already saturates.
  - It can change from one iteration to the next (2.00 Å, 20k, b=500 becomes saturated only later).
- Same cause, second effect: at 20k shots, b=1000 and b=2000 give identical iteration-0 string
  counts (1.00 Å: 262/262; 2.00 Å: 166/166). In those cells "b=2000" is a no-op, not a setting.

**F2. The job seed does not replicate quantum sampling [code].**
- `SQDJob.add_shots` takes a *prefix* of the fixed 200k pool. So 20k ⊂ 50k ⊂ 100k, and the seed
  changes only recovery and subsampling randomness.
- The scarcity of string 227 (0/1, 1/2, 3/4 at 20k/50k/100k) is therefore a single pool realization.
- A replicate that only changes the job seed underestimates run-to-run variance. Replicates must also
  draw new shots (§3).

## 1. Candidate policies

Notation: S* = best shared fixed configuration (selection rule in §3); "tutorial default" = b=1000,
K=2, 100k shots.

### P1. Reduce K after the first iteration
Two variants, which carry very different risk.
- **P1a, deduplicate:** before solving, drop batches whose string sets are identical to another batch's.
- **P1b, shrink K:** after iteration t, set K=1 if the observed batch spread is below τ.

| | P1a, deduplicate | P1b, shrink K on low spread |
|---|---|---|
| Telemetry needed | per-batch string sets or hashes, computed at prep time | `batch_energies` (logged), spread history |
| Decide before spending? | **Yes.** Sets exist after prep (~1 s; prep is 1.4–3.7% of wall), before any solve. | **No.** Spread is known only after paying for K batches. It only informs the *next* iteration. |
| Missing from current telemetry | batch string identities/hashes; pairwise overlap | which batch would have won later (path dependence); occupancies |
| Possible accuracy loss | **None, by construction.** Identical inputs give identical outputs. Must keep RNG consumption unchanged (still draw all K subsamples) so the trajectory is bit-identical. | Loss of the selection lottery. Iteration-1 spread p90 is 17.7–18.5 mHa at 1.30/2.00 Å, so shrinking at iteration 1 is unsafe. Later medians are 0–0.21 mHa, but choosing a different batch changes the whole later path, which spread does not capture. |
| Compare against | the same fixed config without dedup (exact: energies must match bit-for-bit) | **fixed K=1** (cheapest in core-s at seed 11), fixed K=4, and S* |
| Validate without overfitting | Exact equality test; the saving is measured, not predicted. Check on new pools how often saturation occurs (prep-only, no solves). | τ chosen on seed 11 only, then frozen. Live paired runs on new seeds; held-out geometries once at the end. Offline replay cannot validate it, because the trajectory changes. |

**Critical point.** P1b must beat *fixed K=1*, not only K=4. If K=1 throughout reaches the same
accuracy, the whole value of P1b is the iteration-1 lottery. This is plausible from §3.3 of the report
but not shown.

### P2. Match b to the number of distinct configurations
| | |
|---|---|
| Telemetry needed | distinct post-recovery configurations per iteration (not logged; computable at prep) |
| Decide before spending? | **Yes.** The count and the resulting subspace dim are known after prep, before the solve. |
| Missing | the post-recovery distinct count; recovered-only count; per-batch overlap |
| Possible accuracy loss | Capping b at the saturation point costs **zero** accuracy, since larger b is a no-op. Setting b *below* the distinct count shrinks the subspace. Error follows a dim power law (R² 0.74–0.87), so that is a real loss. |
| Compare against | same shots with fixed b; S* |
| Validate | Prediction "saturated ⇒ identical batches and identical dims" checked on new pools with prep only (no solves). |

**Critical point.** A cap on b by itself saves *almost no* core-seconds. With K=1, a b above saturation
produces the same subspace and the same solve time. Its value is twofold:
- it triggers P1a deduplication;
- it tells the job that **more shots, not more b**, is the lever (seed 11: shots dominate at 2.00
  and 1.00 Å).

So P2 should be merged into a single **saturation-aware** rule rather than claimed as a separate saving.

### P3. Stop when marginal improvement per core-second is small
| | |
|---|---|
| Telemetry needed | `best_energy` and `core_seconds` per iteration (logged); `batch_dims` (logged); a cost model refit for 16 orbitals (Dev B's `cost.py` needs `profile_kp`) |
| Decide before spending? | **Partly.** Cost of the next iteration: yes (next dims are known after prep; cost ~ dim^α). Gain of the next iteration: **no**. It must be predicted. |
| Missing | a reliable gain predictor. Candidate [hypothesis]: per-job fit of log(error proxy) vs log(dim), applied to the known next dim. The power law is strong (R² 0.74–0.87), but key-string jumps (19 mHa at 2.00 Å) break it. |
| Possible accuracy loss | Unrecoverable once stopped. Seed 11, iteration 1→10 median gains: 8.1 / 7.7 / 3.9 mHa (2.00 / 1.30 / 1.00 Å). The earlier telemetry-only rule missed 6 of 7 targets. **Highest risk, and also the largest potential saving:** gain per core-second falls 50–100× across iterations. |
| Compare against | fixed T=10; tutorial T=5; **best shared fixed T** (tuned on seed 11); offline oracle stop (upper bound only, never presented as a policy) |
| Validate | Stopping does not change the path already taken, so P3 can be scored **exactly offline** on complete fixed-config trajectories. The new-seed replicate runs (§3) are its test set, at no extra solve cost. ε and the predictor are frozen on seed 11 before any new data is examined. |

## 2. Telemetry instrumentation proposal (Dev A files; not implemented)

Where: `qcs/sqd_step.py` and `qcs/runtime.py` only.
- **No change to `qcs/types.py`.** Write a new `{"type": "iteration_detail"}` JSONL record plus a
  per-run `subspaces.npz` sidecar.
- Fold the fields into `IterationRecord` later, only if Dev B agrees.

| Field | Content | Size per run (10 iterations, K≤4) |
|---|---|---|
| solver occupancies | chosen batch's (α, β) orbital occupancies, 16+16 floats; also the occupancies *used* by this iteration's recovery | ~3 KB |
| subspace identities | per batch: sorted α and β CI strings as uint16 (16 orbitals fit) in npz; blake2b-64 hash plus count in JSONL; pairwise batch Jaccard | ~100 KB npz |
| carryover | sizes of carry_a and carry_b after selection; threshold (1e-4) | trivial |
| recovered-only | distinct post-recovery configurations; distinct valid raw configurations; strings in each batch absent from raw valid shots; strings present only via carryover | trivial |
| per-batch solve | already logged: `batch_energies`, `batch_solve_s`, `batch_peak_mem_mb`. Add per-batch submit and finish times (queue vs solve), and spin² and solver-iteration count if `solve_sci` exposes them | trivial |

Requirements:
1. Instrumentation must **not consume RNG**. Test: energies are bit-identical with instrumentation on
   and off (n2_cas12, two seeds, fast test).
2. Overhead must be under 1% of prep time [measure].
3. Build it on a new branch `feat/runtime-telemetry-v2` after the grid finishes. grid_v1 stays comparable.

## 3. Seed-replication experiment (proposal)

**Purpose.** Measure run-to-run variance before any policy is evaluated. Check whether S* is still best
on new draws. Create the held-out test set for P3.

**Replicate unit.** A *new 200k pool* per replicate (`gen_pools.py` with a new sampling seed, same
circuit, same p_flip=0.01), paired with a new job seed.
- This varies both quantum shot noise and classical randomness (F2).
- Pool generation is CPU-only and done once per geometry and seed.
- Cheaper alternative, if pool generation is too costly: disjoint windows of the existing pool.
  This needs a small `offset` option in `add_shots`, and allows only 2 windows at 100k shots.

**Configuration selection.** The rule is fixed *before* the remaining 17 runs are examined. It uses
only the completed seed-11 grid.
1. **S\*** = shared configuration minimizing worst-case relative core-second regret across the three
   tuning geometries, at each geometry's relative target. Definition as in `relative_targets.py`.
2. **Runner-up** = second-best by the same rule. Tests whether the S* ranking survives new seeds.
3. **Tutorial default** (b=1000, K=2, 100k shots). The practitioner baseline.
4. **Tutorial default with K=1**. A direct fixed-config probe of P1's premise.

The design: 3 tuning geometries × 4 configurations × 3 replicates = **36 runs**. Add **6 runs** for
variance decomposition: S* with 2 new job seeds on the *existing* pool, which separates classical from
quantum variance. Total 42 runs.
- Estimate: roughly 3–4 h sequential at 4 cores [derived from grid_v1 wall times].
- The same preflight and resume-safe runner as grid_v1.

**Analysis (pre-registered).**
- **Paired by replicate:** the same pool and seed across configurations. That gives 9 paired
  observations per comparison (3 geometries × 3 replicates).
- **Primary metric:** core-seconds to reach the per-geometry relative target. Secondary: final error
  at T=10, wall time, peak memory. QPU seconds are reported separately as [modeled].
- **A saving counts only if both hold:**
  1. the sign agrees in all 3 replicates of a geometry, *and*
  2. the paired difference exceeds the replicate spread of S*.

  With 9 pairs, a sign test reaches p ≈ 0.004 only if all 9 agree. Results are reported as median and
  range, not just p-values.
- **Accuracy non-inferiority:** a policy may not lose more than max(1 mHa, the replicate SD of S*) in
  final error versus S* on the same replicate.
- **Then:** P3 is scored offline on these 42 trajectories, with ε frozen. P1a and P2 are checked with
  prep-only reruns. P1b needs its own live paired runs (about 18), only after approval.
- **Held-out geometries 1.10 and 1.60 Å:** used **once**, after all thresholds are frozen.

## 4. Recommendation
Yes. The next contribution should be a **narrow, saturation- and diminishing-returns-aware resource
policy for SQD jobs**, not the general SQD-Goodput scheduler.
- **Why.** In this workload, accuracy is set mainly by which determinants the sampler produces, and a
  scheduler cannot change that. Cost, however, has large, observable, pre-solve signals: saturation and
  next-iteration dim.
- **Expected outcomes, stated before testing:**
  - P1a (deduplication) is a certain saving with zero loss. Its size is configuration-dependent
    (12.9% of K>1 core-s in grid_v1), and it may be small against S* if S* already avoids saturation.
  - P3 (stopping) has the largest potential saving and the highest risk.
  - P1b (shrink K) is unproven against fixed K=1.
  - A legitimate negative result is possible: "a well-chosen fixed configuration captures most of the
    saving." That would still be a publishable finding about SQD resource use.
- **Keep the original hypothesis in the docs** until the replication results are in. Then revise the
  research statement explicitly with both developers.

## 5. Order of work (each step needs approval)
1. Grid finishes. Commit grid_v1 and the analysis (already approved).
2. Freeze the S* selection rule and P3/P1b thresholds on seed 11. Record them in a committed
   pre-registration note.
3. Instrumentation (§2) with a no-RNG-change test.
4. Generate new pools, then run the 42-run replication.
5. Offline evaluation of P3, P1a and P2. Decide on live P1b runs. Held-out evaluation last.
