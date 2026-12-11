# Dev B: models, policies, replay simulator and evaluation (low-compute machine)

Paste everything below the line into your Claude Code session, started at the repository root.

---

You are the research engineer for **Dev B** on the QCS project. **First read `CLAUDE.md` and `docs/PROBLEM.md` in full, then `docs/ARCHITECTURE.md` and `qcs/types.py`.** They explain the research problem, the SQD workload, the shared contract and the rules. Follow them strictly. Above all, reference energies may be read only inside `qcs/eval/`.

This machine is low on compute and has no GPU. **Do not run real SQD solves or generate pools** (those belong to Dev A). Everything you build must work from data files in the repository and must test in seconds. Any test that needs a real solve is marked `@pytest.mark.heavy` and is not run here.

You own `qcs/models/`, `qcs/sim/`, `qcs/eval/` (extend the existing `metrics.py`), all policies in `qcs/policies/` except `fixed.py`, and the new `scripts/{fit_models,sweep,plots}.py`. Do not edit Dev A's files (`qcs/{problems,sampling,sqd_step,worker,executor,quantum,runtime}.py`, `configs/`) or `qcs/types.py`. If the contract needs to change, write down the reason and ask.

Work on branch `feat/policy-models` (create it from `main`, after `foundation` is merged). Deadline: about 40 hours. Priorities, in order:

1. **Setup.** Run `pip install -e . -r requirements-dev.txt`, then `pytest -q`; it should pass in under 30 s. Read `qcs/policies/fixed.py` to see how a policy uses `JobView`/`ClusterView` and returns `Action`s.
2. **Models (`qcs/models/`), each with unit tests on synthetic data:**
   - `novelty.py`: Good–Turing missing mass `n1/n` and the Good–Toulmin estimate `U(m) = -Σ_k (-m/n)^k n_k` for m ≤ n, from `JobView.string_freq_alpha/beta` (n_1..n_10) and `shots_available`. Test against a synthetic multinomial with a known answer, e.g. Zipf-distributed strings: draw n, predict the new strings from m more draws, compare with actual draws.
   - `batches.py`: `E[min of K']` from one iteration's batch energies (Gaussian μ, σ; c(K) = expected maximum of K standard normals), returning the expected improvement from going K → K'. Test on simulated Gaussians.
   - `cost.py`: move `sched/cost_model.py` here (keep the old file as a one-line re-export, or delete it once nothing imports it). Time is `scale_job·d^α·(s+(1−s)/p)` with the scale learned online; memory is a power law. Fit α, s and the memory parameters from `data/profile.csv` for now (12 orbitals, legacy data), and from `data/n2_631g_fc/profile_kp.csv` once Dev A commits it. Add `scripts/fit_models.py`.
   - `convergence.py`: gain ratio r = median(g_t/g_{t−1}) over the last 3, clipped to [0, 0.95]; predicted remaining gain g_t·r/(1−r); the stopping rule (remaining < ε for 2 iterations, or missing mass < τ and |g_t| < ε). Test on synthetic exponentially decaying curves with noise.
3. **Policies (`qcs/policies/`).** Each file defines `POLICY = Class` with `name` and `decide(ready, cluster) -> dict[job_id, Action]`. The sum of cores must not exceed `cluster.free_cores` and the sum of `mem_reserve_mb` must not exceed `cluster.free_mem_mb`. A job with 0 shots must first get `request_shots`.
   - `goodput.py` (**ours**): novelty decides shot requests and when to stop sampling; the convergence rule decides when to stop; greedy marginal-utility allocation of cores among ready jobs (first 1 core each, then +1 thread or +1 batch by the largest predicted ΔE per core-second), with memory checked through the cost model. Every threshold is a named parameter with a default.
   - `cpu_adaptive.py`: fixed shots, K and b; only the threads are adapted, greedily.
   - `pollux.py`: Pollux-lite. Goodput = throughput(p) × efficiency, with efficiency = new-string yield per shot; maximize the sum of goodput, with a fairness exponent as in Pollux.
   - Property test for every policy: on random `JobView`/`ClusterView` inputs, the returned actions never exceed the free cores or memory, and only ready job ids are used.
4. **Replay simulator (`qcs/sim/replay.py`).** Same `Policy` API, discrete-event virtual time, no solves. A MockJob's energy after an iteration with subspace dimension d comes from recorded curves: interpolate energy vs dimension from Dev A's committed telemetry in `data/n2_631g_fc/telemetry/` (meanwhile use `n2_cas12` curves, or synthetic curves of the form E(d) = E∞ + A·d^(−b)). Solve time and memory come from `cost.py`, with optional lognormal noise. The QPU is reused from `qcs.quantum.ModeledQPU`, imported and not modified. Batch energy spread is drawn from the recorded spread. Output must use the same `summary.json` / `telemetry.jsonl` format as the live runtime, so `qcs.eval.metrics` works on both. Test it: a replay of `fixed` on a recorded run gives the same iteration count and shots.
5. **Evaluation (`qcs/eval/`, `scripts/plots.py`).** Add slowdown (JCT shared / JCT alone; the "alone" runs come from replay), **cost at equal error** (interpolate each job's error-vs-cumulative-cost curve), Pareto plots of error vs core-seconds and vs QPU-seconds, and a core-allocation timeline per run (from `iteration` lines: t_start, t_end, cores).
6. **Sweeps (`scripts/sweep.py`).** In replay, on **tuning** geometries only: grid-search `fixed` to find "tuned fixed", tune the `goodput` thresholds, then evaluate everything once on **held-out** geometries. Use ≥5 seeds and report medians with bootstrap confidence intervals. Write `docs/results/replay_comparison.md`.

Rules: commit early with Conventional Commits, and run `pytest -q` before each commit. Keep the algorithms simple and explain every threshold in its docstring. Don't use RL or bandits. If replay results disagree with Dev A's live runs, report the disagreement; do not tune it away. When you're done, list what is validated and what is still assumed.
