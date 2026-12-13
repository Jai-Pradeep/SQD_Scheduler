# Presentation guide: SQD-Goodput (BTP)

A short guide for preparing the presentation without overstating the work. Details and raw data:
[`experiments/README.md`](experiments/README.md). Problem statement: [`docs/PROBLEM.md`](docs/PROBLEM.md).
Architecture: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## 1. Motivation (one slide)
- SQD (sample-based quantum diagonalization) splits a chemistry problem between a QPU (shots suggest electron
  configurations) and a classical computer (diagonalizes the Hamiltonian in the subspace they span).
- Every run has settings: shots, samples per batch b, batches K, threads, iterations. Tutorials fix them by hand.
- Each setting has diminishing returns. With several jobs sharing a QPU and CPU cores, waste in one job slows
  the others.
- **Question:** can a scheduler that only watches the run's own signals (new configurations per shot, batch
  energy spread, energy gain per iteration, solve time) reach the same accuracy at lower cost, without tuning on
  exact answers? ("Goodput" = useful energy improvement per unit of resource.)

## 2. Architecture and workflow
- Shared contract `qcs/types.py`; every policy implements `decide(ready_jobs, cluster)`, so the same policy runs
  live or in replay.
- **Live mode (Dev A):** own SQD stepper `qcs/sqd_step.py` (one iteration at a time, unit-tested equal to the
  official `diagonalize_fermionic_hamiltonian`), pinned worker processes `qcs/worker.py`, modelled FIFO QPU
  `qcs/quantum.py`, event loop `qcs/runtime.py`, JSONL telemetry.
- **Models and policies (Dev B):** novelty (Good–Turing/Good–Toulmin), batch value (best-of-K), convergence,
  cost; policies fixed, goodput (ours), Pollux-like, CPU-adaptive (`qcs/models`, `qcs/policies`).
- **Replay simulator** `qcs/sim` (Dev B) and **evaluation** `qcs/eval` — the only code allowed to read exact
  energies (enforced by a test).
- Batch-3 pipeline `scripts/sweep.py`: tuning grids, selection, frozen parameters, guarded held-out run.
- A drawn architecture diagram is in the BTP report (TikZ); `docs/ARCHITECTURE.md` has the module table.

## 3. Main findings (81 single-job runs, one seed, synthetic samples with p = 0.01 bit flips)
| Finding | Number | Source |
|---|---|---|
| No run reaches chemical accuracy (1.6 mHa) | best 7.61 / 5.05 / 26.32 mHa at 1.00 / 1.30 / 2.00 Å | `REPORT.md` §3.1, fig1 |
| Error follows subspace dimension | log–log slopes −0.45 / −0.48 / −0.41, R² 0.89–0.97 | fig_error_vs_dim |
| Same accuracy, very different cost | ~20× core-seconds across settings | fig5 |
| Extra batches rarely pay | 2.2–5× cost; consistent gain only at 1.30 Å | `REPORT.md` §3.2 |
| Duplicate batches | 18.4% of multi-batch core-seconds | fig4, §3.6 |
| Diminishing returns | gain per core-second falls 32–60× (iteration 2 → 10) | fig2 |
| Classical cost dominates | modelled QPU ≈ 5.5% of job time (median) | §3.5, fig3 |
| Oracle headroom (in-sample) | 32–64% core-second savings | `modules/headroom` |
| Replay is biased | 0.67–0.76 of live strings; cost 0.55–0.91 of live | fig_replay_vs_live |
| Replay b-fold validation | **failed** in both folds, all bond lengths | `06_replay_bfold/RESULTS.md` |
| Real hardware samples (1 geometry) | pipeline works; 0.65% valid shots; 0.53 mHa at d ≈ 3.3M | `07_realdata_n2_631g/RESULTS.md` |
| Controls on the same data (1 run each) | matched random 0.21 mHa, reversed order 1.38 mHa; no measurable hardware advantage | `07_realdata_n2_631g/CONTROLS_REPORT.md` |

## 4. Figures and tables (paths from the repository root)
- `experiments/03_grid_analysis_81/supplementary/fig1_final_error_by_setting.png`
- `experiments/03_grid_analysis_81/supplementary/fig2_iterations_and_diminishing_returns.png`
- `experiments/03_grid_analysis_81/supplementary/fig3_cost_per_iteration_by_b_K.png`
- `experiments/03_grid_analysis_81/supplementary/fig4_duplicate_batches.png`
- `experiments/03_grid_analysis_81/supplementary/fig5_error_vs_core_seconds.png`
- `experiments/05_replay_v0_81/fig_error_vs_dim.png` (and `.pdf`)
- `experiments/05_replay_v0_81/fig_replay_vs_live.png` (and `.pdf`)
- Tables: `experiments/03_grid_analysis_81/REPORT.md` (accuracy, shots, paired K, cost per iteration,
  sensitivity), `experiments/05_replay_v0_81/tables.json`, `experiments/06_replay_bfold/RESULTS.md`
  (validation criteria), `experiments/07_realdata_n2_631g/RESULTS.md` (per-iteration hardware run),
  `experiments/07_realdata_n2_631g/CONTROLS_REPORT.md` (hardware vs controls, per iteration).

## 5. Failed approaches and lessons
- **Stand-in sampler** (`scripts/trial_sqd.py`): not real SQD (no batches, no recovery); replaced. Its 12-orbital
  cost model is still what the policies use — a known weakness.
- **Wrapping the official SQD function** failed for scheduling (settings fixed at call time) → own stepper.
- **LUCJ without `optimize=True`** gave ~99% Hartree–Fock samples (almost no new configurations).
- **Memory** was expected to be a constraint; peak was 105 MB on the synthetic grid, so it is not (the real-data
  runs peaked at 1.14 GB, still far below the 7.5 GB available).
- **Interim analyses** on partial data overstated effects (e.g. 38× → ~20×) → always recompute on complete data.
- **Replay** looked plausible until compared with live runs; silent flat extrapolation made it optimistic; it then
  failed the pre-registered validation. Lesson: validate a simulator before using it to rank anything.
- **Host sleep** interrupted the grid once; monotonic timing kept costs valid.

## 6. The evidence in five parts (one slide)
1. **81-run synthetic study — established (one seed, synthetic samples, in-sample):** settings change the cost
   of the same accuracy by ~20×; there is measurable waste (duplicate and unhelpful batches, late iterations);
   oracle headroom 32–64%. No run reached chemical accuracy.
2. **Replay validation — failed to establish** that the replay simulator predicts live string counts, cost or
   time (outcome C in both folds); only cost *ordering* passed. Replay cannot be used to tune or rank policies.
3. **Real-data validation — established** that the unchanged pipeline processes published IBM hardware samples
   end to end and reaches 0.53 mHa from FCI at one geometry. Bit order could not be verified.
4. **Controls — showed** that samples with the same electron counts but random orbital positions reached 0.21 mHa
   and reversed bit order 1.38 mHa (one run each; all three runs reached 1.6 mHa). No measurable advantage
   from the hardware sample distribution was demonstrated; recovery and classical diagonalization are major
   contributors.
5. **Unproven:** that Goodput or any adaptive policy saves resources, any ranking of policies, and anything about
   multi-user scheduling (mutual slowdown, fairness, throughput). None of these was evaluated.

## 7. Claims we can safely make
- We built a working prototype: SQD stepper equal to the official function, live concurrent runtime, logging,
  models, four policies, replay simulator, evaluation and a guarded tuning/held-out pipeline (100 tests pass).
- On our synthetic N2 workload (one seed), settings change the cost of the same accuracy by ~20×, and there is
  measurable waste (duplicate batches, unhelpful extra batches, late iterations).
- In-sample, an oracle choosing settings per molecule could save roughly a third to two thirds of compute.
- Our replay simulator is not yet accurate enough to evaluate policies, and we showed this with a pre-specified test.
- Our pipeline processes real published hardware samples end to end.
- On one geometry of the published N2/6-31G hardware data, the hardware run, a matched random control and a
  reversed-order control all reached the 1.6 mHa threshold within 10 iterations (0.53 / 0.21 / 1.38 mHa).
- In that single experiment, no measurable advantage from the hardware sample distribution was demonstrated: the
  hardware vs random difference (0.31 mHa) is below our 0.5 mHa threshold for single runs, and the random control
  used a larger subspace and about 15% more CPU time.
- Configuration recovery and classical diagonalization over a large subspace (3.2–3.7M determinants) are important
  contributors to the accuracy on these data.

## 8. Claims we must NOT make
- That Goodput (or any adaptive policy) saves resources — it was never tuned, run live or evaluated.
- That any policy ranks above another.
- That results generalise beyond one molecule, three bond lengths, one seed, synthetic noise, one laptop.
- That QPU times are real (they are modelled) or that jobs' mutual slowdown was measured (it was not).
- That we reach chemical accuracy on the main grid (we do not).
- That the hardware-sample run "beats" the published result or shows quantum benefit: versions and settings
  differ, and the samples are near-uniform noise.
- That random samples are better than hardware samples, or that the hardware samples contain no useful
  information (one run per condition, one geometry, one seed).
- That bit order matters, or that the original bit order is verified (neither is established).
- That the draft pre-registration governed the experiments (it is an unapproved draft).
- Any number from `experiments/04_interim_analyses_SUPERSEDED/`.
- The smoke test (8-orbital tutorial problem, 0.128 mHa) as a performance result: it is a functional check only,
  and an earlier recorded smoke run with the same config gave 18.5 mHa (`experiments/README.md` §1).
