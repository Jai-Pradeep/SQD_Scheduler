# QCS: Problem description

**Project:** Progress-aware allocation of quantum samples and classical processors (B.Tech research project).
**Direction:** P1, "SQD-Goodput": co-adaptive sampling, subspace size and parallelism, with no oracle tuning.

This document is self-contained. Read it before working on any part of the code.

---

## 1. The workload: Sample-based Quantum Diagonalization (SQD)

SQD estimates the ground-state energy of a molecule. Each iteration has a quantum stage and a classical stage, and the two alternate.

1. **Quantum sampling.** A quantum circuit is measured many times. Each measurement ("shot") gives a bitstring of 2·norb bits: one **α string** (which spin-up orbitals hold an electron) and one **β string** (spin-down). An (α, β) pair is one **configuration** (a determinant). Here the circuit is the LUCJ ansatz from the IBM tutorial, simulated with ffsim. Hardware noise is *modeled* by flipping each bit with probability `p_flip` (default 0.01).
2. **Configuration recovery.** Noisy shots can have the wrong number of electrons. Using the average orbital occupancies from the previous iteration, they are corrected into valid configurations (`qiskit_addon_sqd.configuration_recovery.recover_configurations`).
3. **Batches.** `num_batches` (**K**) batches are subsampled from the recovered configurations, each with `samples_per_batch` (**b**) bitstrings.
4. **Subspace.** Each batch becomes a set of CI strings per spin. The subspace is the Cartesian product α-strings × β-strings, so its dimension is `d ≈ (#strings)²`. Strings carried over from the previous iteration are added. `max_dim` caps the strings per spin, so d ≤ max_dim².
5. **Diagonalization (the expensive classical stage).** The Hamiltonian is projected onto each subspace and its lowest eigenvalue is found (PySCF selected-CI Davidson, called through `qiskit_addon_sqd.fermion.solve_sci`). Time grows roughly as d^0.73 and memory grows with d. The energy is **variational**: it is always ≥ the exact answer, and a better subspace gives a lower energy.
6. **Choose and carry over.** The lowest-energy batch wins. Its occupancies seed the next recovery, and its high-weight strings are carried into the next subspaces.
7. Repeat. More shots and larger subspaces usually lower the energy, **with diminishing returns**: repeated shots bring no new strings, and later iterations gain less and less.

Our code reproduces the official loop (`diagonalize_fermionic_hamiltonian` with `StandardPolicy`) exactly, iteration by iteration. This is verified by `tests/test_sqd_step.py`. The official function cannot add shots or change K or b between iterations, which is why we have our own stepper (`qcs/sqd_step.py`).

## 2. The problem

Several SQD jobs (different molecules or bond lengths) run at once and share:
- **one QPU**: modeled as a FIFO queue with service time `overhead_s + shots × per_shot_s`. Quantum time is **modeled, never measured**, and is reported separately from classical time;
- **C CPU cores** (physical cores; here 6–7 of 8) and **M MB of memory**.

Before each iteration of each job, a **policy** decides:

| Decision | Field in `qcs.types.Action` | Effect |
|---|---|---|
| How many new shots to request | `request_shots` | QPU time; can bring new strings, with diminishing returns |
| Subspace size | `samples_per_batch`, `max_dim` | Larger subspaces give lower energy at higher time and memory cost |
| How many independent batches | `num_batches` (K) | More chances at a good subspace (the best of K counts); costs K × solves |
| Threads per batch | `threads_per_batch` (p) | Faster solve with diminishing returns (Amdahl, about 24% serial; 4 → 8 threads gains little) |
| Stop | `stop` | The job returns its best energy so far and frees its resources |

Today a user fixes these settings by guesswork, using the same values for every molecule, e.g. the tutorial's b = 1000, K = 2, 5 iterations.

## 3. Why it matters (answer to "what does the client gain beyond speed?")

Accepting worse accuracy in exchange for speed is a trade-off everyone already knows exists. It is **not** our claim. We claim:

1. **Same quality at lower cost**: fewer QPU shots (the scarce, billed resource) and fewer core-seconds.
2. **No oracle**: the "best fixed settings" can only be found by tuning on molecules whose exact answer is known. A real user with a new molecule cannot do that. Our policy adapts online from telemetry, so it should get close to the per-molecule optimum on molecules it never saw.
3. **Less harm to other users**: when jobs share the machine, resources freed by a converged job go to others. We measure the slowdown each policy imposes on other jobs.
4. **A defensible stopping point**: we stop on predicted remaining improvement instead of an arbitrary iteration count.

## 4. Hypothesis and what we must show

**H:** on held-out molecules or geometries, an online policy using only observed telemetry reaches the same error (checked afterwards against exact references) at lower total cost, i.e. QPU-seconds, core-seconds and mean/p95 completion time (JCT), than (a) tutorial-default fixed settings, (b) the best fixed settings tuned on the *other* (tuning) molecules, and (c) a Pollux-style goodput policy.

**Must demonstrate:**
- **Headroom first:** an offline oracle (best per-job settings, found using references) beats the best fixed setting by a meaningful margin. If it doesn't, nothing can be gained and we must say so.
- Cost at equal error, and a Pareto plot of error vs cost, for every policy.
- An ablation: remove each component (novelty model, batch/thread split, stopping rule) and show what each contributes.
- Held-out generalization: policies are tuned only on the `tuning` entries of `data/<problem>/split.json`.

## 5. P1 mechanisms (what "our policy" contains)

All of them use only telemetry in `JobView` / `IterationRecord`. They are deliberately simple and interpretable, because each job has only 3–10 iterations.

- **Value of more shots (Good–Turing / Good–Toulmin).** From the counts `string_freq_alpha/beta` = (n₁, n₂, …), where n_k is the number of distinct strings seen exactly k times among n shots. Missing mass ≈ n₁/n is the chance that the next shot brings a new string. The expected number of new strings from m more shots is `U(m) = −Σ_k (−m/n)^k n_k`, reliable for m ≤ n, so a request is capped at doubling the current shots. When the missing mass is small, stop asking for shots.
- **Value of more batches.** Treat the K batch energies of an iteration as Gaussian (μ, σ). Then `E[min of K'] ≈ μ − σ·c(K')` with c(1)=0, c(2)=0.564, c(3)=0.846, c(4)=1.029, c(8)=1.424. This needs K ≥ 2 to estimate σ.
- **Time and memory cost.** `t(d, p) = scale_job · d^α · (s + (1−s)/p)`, where α and s are shared and `scale_job` is learned online from the job's own solves. Memory is a power law in strings. See `sched/cost_model.py` (to be moved to `qcs/models/cost.py`). Refit it for each problem from profiling data.
- **Convergence and stopping.** Gains g_t = E_{t−1} − E_t. r = median of g_t/g_{t−1} over the last 3 iterations, clipped to [0, 0.95]. Predicted remaining gain = g_t·r/(1−r). Stop when it is < ε (default 0.5 mHa) for 2 iterations in a row, or when missing mass is small and |g_t| < ε, or when the budget is exhausted.
- **Allocation (greedy marginal utility).** Utility = predicted ΔE (mHa) / (core-seconds + λ·QPU-seconds). Absolute mHa is appropriate because chemical accuracy, 1.6 mHa, is absolute. Give every ready job 1 core first, then give each remaining core to the (job, +1 thread or +1 batch) option with the largest marginal utility, subject to memory. Greedy allocation is optimal when the utilities are concave, which is the diminishing-returns case.
- **Not used, on purpose:** RL, bandits, MPC, Lyapunov methods. There is too little data per job, and they add opacity without a demonstrated need.

## 6. Baselines

| Baseline | Definition |
|---|---|
| `fixed` (tutorial default) | b=1000, K=2, p=1, 5 iterations, same for all jobs, FCFS cores |
| tuned fixed | `fixed` with the best grid point on the **tuning** split, applied to held-out jobs |
| oracle fixed | best grid point **per job**, chosen with references. Upper bound only |
| CPU-only adaptive | fixed shots, K and b; greedy thread allocation |
| Pollux-lite | goodput = throughput(p) × efficiency, with efficiency = new-string yield; greedy |
| Qonductor-/IBM-workflow-inspired | postponed until those papers are read; must state exactly what is reproduced |

## 7. Metrics

Per job and in total: error vs reference (mHa) and whether it is < 1.6 mHa; JCT (s); iterations; shots; QPU service and wait (modeled s); core-seconds (allocated); recovery/prep time; peak memory (MB); slowdown = JCT_shared / JCT_alone; makespan; throughput. Headline: **cost at equal error** and **error-vs-cost Pareto curves**.

## 8. Rules

- **Reference energies are for evaluation only.** They live in `data/<problem>/ref/` and may be read only by `qcs/eval/`. `tests/test_foundation.py` fails if other code mentions them.
- Never tune on `held_out` jobs. Do not change `split.json` after seeing results.
- Quantum time is modeled; classical time is measured. Never mix them without labeling which is which.
- Report failures and negative results honestly. A small headroom is a finding, not a bug to hide.

## 9. Problems (sizes) available

| Problem | Orbitals, electrons | FCI space | Use |
|---|---|---|---|
| `n2_sto6g` | 8, (5,5) | 3,136 | tutorial simulator example: smoke test (reaches 0.128 mHa with the committed pool, as the tutorial does; an earlier recorded smoke run gave 18.5 mHa, see `experiments/README.md` §1) |
| `n2_cas12` | 12, (5,5) | 627k | fast development (solves ≈ 1–4 s) |
| `n2_631g_fc` | 16, (5,5) | 19.1M | **main experiment**: measured with 20k shots, b=250/500/1000 gives d=12k/27k/68k, 2.3/4.2/9.2 s on 1 thread, 1.0/1.6/3.3 s on 4 threads, error 16.5 mHa after one iteration |

**Measured caveat about memory:** LUCJ samples are concentrated (169 distinct α strings out of 4,368 at 20k shots), so subspaces stay small and peak memory per solve was ≤ 15 MB above baseline. **Memory is not a binding constraint at laptop scale with these samples.** Keep the memory model and the memory checks in the scheduler, but do not present memory as a motivation unless a larger configuration makes it bind, e.g. more shots, a larger `max_dim`, a larger active space, or the HPC path.

Geometries: N–N bond 0.9, 1.0, 1.1, 1.3, 1.6, 2.0 Å. Tuning: 1.0, 1.3, 2.0. Held out: 0.9, 1.1, 1.6. Each pool has 200k shots in a fixed order, and a job asking for n more shots receives the next n, so every policy sees identical samples.

## 10. Known limitations (state them in any write-up)

1. Simulated LUCJ samples plus modeled bit-flip noise are not real hardware noise.
2. Only one molecule (N₂ at several bond lengths). A held-out *molecule* is still needed for the final claim.
3. Laptop scale (6–7 cores, about 7.5 GB). The `qiskit-addon-sqd-hpc` path is future work.
4. Recovery and subsampling run in the runtime process and are counted as `prep_s`.
5. The memory measurement is peak RSS above the worker's baseline, per solve.

## 11. Related work (read in this order if you need it)

- Pollux (Qiao et al., OSDI 2021): goodput = throughput × statistical efficiency; co-adapts resources and batch size.
- SLAQ (Zhang et al., SoCC 2017) and Optimus (Peng et al., EuroSys 2018): allocation by quality improvement and convergence prediction. Our allocation idea alone is **not** novel; the SQD-specific signals are.
- Qonductor (Giortamis et al., SC 2025): hybrid quantum-classical cloud orchestration.
- Robledo-Moreno et al., "Chemistry Beyond Exact Solutions on a Quantum-Centric Supercomputer" (arXiv:2405.05068): SQD and configuration recovery.
- IBM SQD tutorial: https://quantum.cloud.ibm.com/docs/en/tutorials/sample-based-quantum-diagonalization
