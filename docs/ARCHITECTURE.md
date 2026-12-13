# QCS: Architecture

```
            configs/*.toml ──► scripts/run_experiment.py
                                     │
                                     ▼
 ┌──────────────────────── qcs/runtime.py (event loop, one thread) ────────────────────────┐
 │  arrivals ─► ModeledQPU (qcs/quantum.py) ── shots ─► SQDJob (qcs/sqd_step.py)           │
 │                                                       │ prepare(): recovery+subsample   │
 │  Policy.decide(ready JobViews, ClusterView) ◄─────────┤ (prep_s, in this process)       │
 │        │ Actions (shots / K,b,p,max_dim / stop)       ▼                                 │
 │        └──────────────────────────────► Executor (qcs/executor.py): core slots +        │
 │                                          persistent spawn workers (qcs/worker.py):     │
 │                                          pin CPUs, limit threads, solve_sci, peak mem   │
 │  telemetry.jsonl + summary.json  ◄──────── IterationRecord / QuantumRecord (qcs/types)  │
 └──────────────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
          qcs/eval/metrics.py (+ reference energies; the ONLY reader of data/*/ref)
```

## Modules and owners

| Path | Purpose | Owner |
|---|---|---|
| `qcs/types.py` | **Shared contract**: `Action`, `IterationRecord`, `QuantumRecord`, `JobView`, `ClusterView`, `Policy`. Changes need both devs. | both |
| `qcs/problems.py` | Molecule → integrals, CCSD amplitudes (tutorial construction) | A |
| `qcs/sampling.py` | LUCJ statevector sampling (ffsim, `optimize=True`), bit-flip noise, pool I/O, bitstring layout | A |
| `qcs/sqd_step.py` | `SQDJob`: one SQD iteration at a time, equivalent to the official loop | A |
| `qcs/worker.py` | One batch solve in a worker process: affinity, threads, timing, peak memory, carryover | A |
| `qcs/executor.py` | Physical-core slots and a process pool | A |
| `qcs/quantum.py` | Modeled FIFO QPU | A |
| `qcs/runtime.py` | Live event loop, validation of policy actions, telemetry | A |
| `qcs/policies/fixed.py` | Fixed baseline | A |
| `qcs/policies/<other>.py` | Other policies: `goodput` (ours), `cpu_adaptive`, `pollux`, `oracle` | B |
| `qcs/models/` | novelty (Good–Turing/Toulmin), batches, convergence, cost | B |
| `qcs/sim/` | Replay simulator: the same `Policy` API, driven by recorded telemetry and cost models | B |
| `qcs/eval/` | Metrics, plots, reference energies | B (A wrote the first version) |
| `scripts/gen_pools.py`, `scripts/profile_kp.py`, `configs/` | Workload generation, profiling, experiment configs | A |
| `scripts/sweep.py`, `scripts/plots.py`, `scripts/fit_models.py` | Policy sweeps in replay, figures | B |
| legacy: `scripts/trial_sqd.py`, `make_pools.py`, `profile_solver.py`, `fit_cost_model.py`, `sched/` | First trial (stand-in sampler, no recovery/batches). Kept for reference; do not extend. | none |

## Execution model

- **Live mode** (`qcs.runtime`): real solves on pinned physical cores, measured wall time and peak memory; the QPU is modeled, and the runtime waits for each request's modeled completion time.
  - A policy is called only at decision points (arrival, shots arrived, batch or iteration finished), and only for READY jobs (nothing in flight).
  - The runtime rejects an action that exceeds free cores or free memory (`PolicyError`), or that leaves every job idle with nothing running (deadlock).
  - Cores are released per batch as soon as that batch finishes.
  - Physical core 0 is left for the runtime process when `total_cores` is below the number of physical cores.
- **Replay mode** (`qcs.sim`, Dev B): a discrete-event simulator with the same `Policy` API. Solve times and memory come from the cost model or recorded telemetry, and energies from recorded curves (`IterationRecord`s from live runs). Its purpose is fast sweeps over many policies and seeds on a laptop without solves. Live runs validate its conclusions.

## Data layout

```
data/<problem>/pools/<N2_x.xx>.npz   integrals (hcore, eri, ecore, norb, nelec) + shots (alpha, beta int64) + p_flip
data/<problem>/ref/<N2_x.xx>.json    {"e_ref": FCI energy}  EVALUATION ONLY
data/<problem>/split.json            {"tuning": [...], "held_out": [...]}  never edited after results are seen
data/pools, data/ref, data/profile*.csv, data/cost_model.json   legacy trial data (stand-in sampler, CAS12)
results/<timestamp>_<config>_<policy>/{config.json, telemetry.jsonl, summary.json}   (gitignored)
```

`telemetry.jsonl` holds one JSON object per line, with `type` ∈ {`run`, `arrival`, `decision`, `quantum`, `iteration`, `job_done`}. An `iteration` line has exactly the fields of `IterationRecord`; a `quantum` line has the `QuantumRecord` fields plus `wait_s` and `service_s`.

## Verified facts the design relies on

- The stepper reproduces `diagonalize_fermionic_hamiltonian` (StandardPolicy, symmetrize_spin, HF initial occupancies, `solve_sci_batch(spin_sq=0, max_cycle=200)`) energy for energy, including noisy pools and `max_dim`.
- `n2_sto6g` matches the tutorial: HF -108.464958, CCSD -108.593331, FCI -108.595987, and SQD error 0.128 mHa (with the committed pool; an earlier recorded smoke run gave 18.5 mHa, see `experiments/README.md` §1).
- LUCJ must be built with `optimize=True`. Without it, the state is about 99% Hartree–Fock and sampling yields almost no new strings.
- WSL2 supports resetting the per-process peak-RSS counter (`/proc/self/clear_refs` = 5), so persistent workers can measure peak memory per solve.
- Laptop: 8 physical / 16 logical cores, about 7.5 GB RAM in WSL. The FCI reference for the 16-orbital problem takes about 7 min on 4 threads.
- 16-orbital sizing (20k shots): d = 12k / 27k / 68k gives 2.3 / 4.2 / 9.2 s on 1 thread and 1.0 / 1.6 / 3.3 s on 4 threads, with ≤ 15 MB peak above baseline. Memory is **not** binding at this scale.
