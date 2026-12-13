# Dev B, batch 1: models and policies (review notes)

Branch: `feat/policy-models` (created from `main` at `cad94ef`). **Nothing is committed.** Every file below is in
the working tree for you to review, commit and push.

Status: `pytest -q` passes, 48 passed (12 existing + 36 new) and 1 heavy test deselected. The new tests take
about 1 s of the run. The rest goes to the existing runtime tests, mostly library imports from `/mnt/c` (see the
venv note at the end).

---

## 1. What was built

| File | Lines | What it does |
|---|---|---|
| `qcs/models/novelty.py` | ~65 | Value of more shots: Good–Turing missing mass, Good–Toulmin new-string estimate |
| `qcs/models/batches.py` | ~70 | Value of more batches: c(K), expected min of K batch energies, pooled batch spread σ |
| `qcs/models/convergence.py` | ~105 | Gains, gain ratio r, remaining and next gain, the stopping rule `StopRule` |
| `qcs/models/cost.py` | ~140 | Solve-time and memory model (moved from `sched/cost_model.py`), fitting functions, next-iteration size prediction |
| `qcs/policies/_common.py` | ~60 | Small helpers shared by the three adaptive policies (cost view, memory reservation, `Plan`) |
| `qcs/policies/goodput.py` | ~190 | **Our policy**: novelty-driven shots, convergence stopping, greedy marginal-utility allocation of cores |
| `qcs/policies/cpu_adaptive.py` | ~90 | Baseline/ablation: `fixed` but threads adapted greedily |
| `qcs/policies/pollux.py` | ~115 | Baseline: Pollux-lite (goodput = throughput × efficiency, fairness exponent ρ) |
| `scripts/fit_models.py` | ~110 | Fits the cost model from profiling CSVs (tuning pools only) and reports held-out prediction error |
| `sched/cost_model.py` | 1 | Now a one-line re-export of `qcs.models.cost` (legacy; nothing imports it) |
| `tests/synth.py` | ~35 | Builders for synthetic `JobView`/`IterationRecord` (no solves) |
| `tests/test_models.py` | ~210 | 18 tests for the four models |
| `tests/test_policies.py` | ~195 | 18 tests: random-input properties, liveness, goodput behavior, synthetic closed loop |

Not touched: `qcs/types.py`, all of Dev A's files, `split.json`, `data/cost_model.json`.

---

## 2. The code, briefly

### `qcs/models/novelty.py`: are more shots worth it?
- `missing_mass(freq, n)` returns `n1 / n`, the chance that the next shot shows a string never seen before.
- `good_toulmin(freq, n, m)` returns `U(m) = −Σ (−m/n)^k n_k`, the expected number of new strings from `m` more
  shots. `t = m/n` is capped at 1, because the estimate becomes unreliable beyond doubling the shots.
- `job_missing_mass(job)` and `job_new_strings(job, m)` apply these to a `JobView`, over both spins.
- **What counts as n:** the runtime counts only valid-weight strings but over *all* shots, so we use n = shots
  received. Then n1/n means "the chance a new shot is valid *and* new", which is exactly what a shot request buys.
  `U(m)` depends only on m/n, so it doesn't matter that only part of the shots are valid.

### `qcs/models/batches.py`: are more batches worth it?
- `c_k(K)` is the expected maximum of K standard normals, computed by numerical integration
  (c(2) = 0.5642 = 1/√π, c(4) = 1.0294, c(8) = 1.4236).
- `expected_min(mu, sigma, K) = mu − sigma·c(K)`, and `gain_more_batches(sigma, K, K')` is the expected extra
  lowering from K' batches instead of K.
- `recent_sigma(history)` pools the batch-energy variance over the last 3 iterations that had K ≥ 2. A single
  K = 2 iteration gives only 1 degree of freedom, which is too noisy on its own.

### `qcs/models/convergence.py`: when to stop?
- `gains_mha(best_energies)` gives `g_t = (E_{t−1} − E_t)·1000`, computed on the job's *best* energy so far.
- `gain_ratio(g)` is the median of g_t/g_{t−1} over the last 3 pairs, clipped to [0, 0.95]. Two zero gains in a
  row give a ratio of 0 ("stalled"). A zero gain followed by a positive one is skipped, because the ratio is
  undefined.
- `remaining_gain(g) = g_t·r/(1−r)` is the rest of the geometric series. `next_gain(g) = g_t·r` is the gain
  predicted for the next iteration.
- `StopRule.check(best_energies, missing_mass)` returns `"converged"` or `"saturated"`, or None to continue.

### `qcs/models/cost.py`: what does a solve cost?
- This is the same model and JSON file as before: `t = scale_job·d^α·(s + (1−s)/p)` and
  `m = (m0 + b·n^g)(1 + k(p−1))`. α and s are shared by all jobs. `scale_job` is learned online from the job's
  own measured solves (`CostModel.for_job(job)` replays its history).
- `predict_strings` / `predict_dim` estimate the next iteration's subspace: last iteration's mean, or the number
  of distinct strings seen so far before the first iteration.
- `fit_time` and `fit_memory` are the old script's fitting code, moved here so they can be tested.

### `qcs/policies/goodput.py`: our policy
For each ready job, in this order:
1. **First shots.** A job with no shots requests `initial_shots` (20k, the same as `fixed`).
2. **Stop?** Stop if `StopRule` fires, or if `max_iterations` (12) is reached. If the pool has no shots left,
   sampling counts as saturated.
3. **More shots?** Request `0.5 × current shots` if all three hold: the missing mass is ≥ τ = 0.002, Good–Toulmin
   predicts ≥ 10 new strings, and the job isn't predicted to be nearly converged. The shots are requested in the
   same action as the solve, so they arrive while the job is solving.
4. **Cores.** The value of one iteration with K batches is
   `G(K) = next_gain + σ·(c(K) − c(K_last))` mHa, and the job's progress rate is `G(K) / T(p)`, where T(p) is the
   predicted iteration time.
   - *Base:* each job gets K0 batches × 1 thread, in order of rate per core. K0 = 2 on the first iteration (so σ
     can be measured) and 1 afterwards.
   - *Greedy:* repeatedly take the best "+1 batch" or "+1 thread" option across all jobs, ranked by extra rate
     per extra core. An option is taken only if the extra core is at least `min_marginal_frac` (0.5) as
     productive as the job's existing cores. This keeps cores from going to near-useless threads, which would
     inflate allocated core-seconds.
5. **Memory.** Each plan reserves `K × predicted peak per batch × 1.5`. If nothing is running and nothing fits,
   the best job still gets 1 core with its reservation clipped to the free memory, to avoid a deadlock.

Before the second iteration there is no measured gain, so the policy uses `g_prior_mha = 10`
(PROBLEM.md reports an error of 16.5 mHa after one iteration).

### `qcs/policies/cpu_adaptive.py`: ablation, threads only
This is the same as `fixed` (same shots, K, b, iteration count and first-come-first-served admission). Spare
cores then go out as "+1 thread for all K batches of one job", using the cost model and the same 0.5 guard. If K
is larger than the total cores, K is clipped (otherwise the job could never run).

### `qcs/policies/pollux.py`: Pollux-lite
- What it reproduces from Pollux: goodput = throughput (1/T(p)) × efficiency (missing mass), per-job speedup
  normalized to a fair share, a fairness exponent ρ = −1, greedy maximization, and shots treated as the
  "batch size" that is co-adapted (request more while efficiency ≥ 0.002).
- What it doesn't reproduce: Pollux's online throughput fitting, re-allocation of running jobs, and its genetic
  optimizer.
- Pollux doesn't decide when a job ends, so stopping is a fixed iteration count, as in `fixed`.
- The module docstring spells all of this out, so the write-up can state exactly what was reproduced.

### `scripts/fit_models.py`
```
python scripts/fit_models.py                         # legacy 12-orbital data/profile.csv
python scripts/fit_models.py --profile data/n2_631g_fc/profile_kp.csv \
    --split data/n2_631g_fc/split.json --out data/n2_631g_fc/cost_model.json   # once Dev A commits it
```
It accepts column aliases (`threads`, `solve_s`, `strings`, ...), since the format of `profile_kp.csv` isn't known
yet.

---

## 3. How it was checked

| Check | Result |
|---|---|
| Refit of `data/profile.csv` with the moved code, written to a scratch file | Same values as the committed `data/cost_model.json`: α = 0.727, s = 0.242, memory m0 = 7.76, g = 2.18 |
| Held-out prediction (legacy data, scale from the pool's first solve) | time: median error 6–7%, worst 17–19%; memory: median 8%, worst 16% |
| c(K) | Matches the PROBLEM.md table to 4 decimals; E[min of 4] matches a 200k-sample simulation |
| Good–Toulmin on synthetic Zipf (200 repetitions) | Mean prediction within 5% of the realized count (t = 0.25, 0.5), within 10% (t = 1) |
| Good–Toulmin on **real tuning pools** (cas12 + 631g, n = 5k/10k/20k, m = n/2) | Total predicted vs realized within 25% (test). Single cases are off by up to about ×2 (Poisson noise on counts of 10–50) |
| Missing mass on Zipf | Within 5% of the true unseen probability mass |
| σ pooling | Recovers the true σ within 10% from 200 K = 2 iterations |
| Convergence on noisy geometric curves (20 seeds) | Always stops within 1.6 mHa of the limit; with no noise it never stops while ≥ 0.5 mHa remains |
| Policy properties, 300 random inputs per policy | Cores ≤ free, memory ≤ free, only ready job ids, no cores for a job with 0 shots, `stop` carries nothing else |
| Liveness (idle cluster) | Every policy always starts or stops something, so the runtime never sees a deadlock |
| Synthetic closed loop (3 jobs, 6 cores) | Every policy stops every job within 12 iterations |
| **Live smoke run** (`configs/smoke.toml`, n2_sto6g, 1 job, 2 cores) | `goodput`, `cpu_adaptive` and `pollux` ran through the real runtime with no `PolicyError`. All reach 0.743 mHa. `goodput` used 3 iterations, the others 5. One toy job: not evidence for or against anything. |

All results come from `pytest -q` (WSL, Python 3.12), except the live runs, which came from
`python scripts/run_experiment.py configs/smoke.toml --policy <name> --quiet`. Their output is in `results/`
(gitignored).

---

## 4. Changes from the spec (please review)

1. **Stopping rule 2 now uses patience.** PROBLEM.md §5 says: stop when the missing mass is small and |g_t| < ε
   (the last gain only). In the synthetic closed loop with batch noise, that version stopped jobs with 1–2 mHa
   still to gain, even while rule 1's own forecast was still above ε. Rule 2 now requires the last `patience` (2)
   gains to be below ε, the same patience as rule 1. Afterwards, every stop landed within about 0.6 mHa of the
   limit. If you agree, PROBLEM.md §5 should be updated to match.
2. **Shot requests are `0.5 × current shots`** rather than "up to doubling". Good–Toulmin is less noisy at
   t = 0.5 (see the pool check). This is the parameter `shot_growth`, capped at 1.
3. **`goodput` doesn't adapt b (`samples_per_batch`) or `max_dim` yet.** They are fixed parameters (b = 1000).
   PROBLEM.md lists subspace size as a decision. There's no model of "energy vs b" until Dev A's telemetry
   exists, so this is left for later rather than guessed now.

## 5. Findings for Dev A (`fixed.py`, their file, not edited)

On inputs the real configs never produce, `fixed`:
- launches a solve for a job with 0 shots when the pool is empty (the runtime would raise `PolicyError`);
- deadlocks when `total_cores < num_batches × threads_per_batch`.

For `fixed` only, the tests avoid these two inputs (see `REALISTIC_ONLY` in `tests/test_policies.py`). Worth a
two-line fix on Dev A's side.

## 6. Assumptions still to be validated (batch 2/3)

- **The cost model is fitted on legacy 12-orbital data.** α and s should be refit from `profile_kp.csv`. The
  default per-job scale before the first solve is a guess (0.0012), but it's replaced after one measured solve.
- **Small problems never calibrate the time scale:** solves with d < 10,000 are ignored. On n2_sto6g the policy
  therefore gave 2 threads to a 0.03 s solve. This doesn't affect the main problem (d = 12k–68k).
- **The Gaussian batch model assumes independent batches.** Batches share carried-over strings, so the real
  benefit of more batches is probably smaller.
- **New strings are not converted into energy.** Shots are requested on novelty alone. Many singletons are
  bit-flip noise strings, and a rare string enters a b = 1000 batch with low probability. Whether new strings
  lower the energy has to come from telemetry.
- **The default thresholds are reasoned, not tuned.** τ = 0.002, min_new_strings = 10, g_prior = 10 mHa,
  σ_prior = 1 mHa and min_marginal_frac = 0.5 are explained in the docstrings. They will be tuned on the tuning
  split in batch 3.
- **The closed-loop test only checks validity and termination.** Its synthetic energies don't depend on shots
  or subspace size, so it says nothing about which policy is better.

## 7. Before you commit

- `CLAUDE.md` has your own uncommitted edits. Decide whether they belong in this PR.
- Suggested commits:
  `feat: models for novelty, batches, convergence and cost` /
  `feat: goodput, cpu_adaptive and pollux policies` /
  `test: model and policy property tests` /
  `docs: batch 1 review notes`.
- **Venv speed:** the full suite takes about 110 s here, against the 30 s target, because the venv is on
  `/mnt/c`. Importing pyscf/qiskit takes 39 s, and the runtime tests' worker processes import them again. A venv
  in `~/venvs/qcs` should fix it.
