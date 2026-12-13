# Experiments index

Every experiment of the project so far, where its raw results are, how to reproduce it, and what it does and does
not establish. Read this together with [`docs/PROBLEM.md`](../docs/PROBLEM.md) and
[`docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md). For the presentation, see
[`PRESENTATION_GUIDE.md`](../PRESENTATION_GUIDE.md).

**Labels used throughout:** *measured* = classical time on our laptop (AMD Ryzen 7 7840HS, WSL2, 7.5 GB);
*modelled* = QPU time (2 s + 0.2 ms per shot; no real QPU was used); *derived* = error against the exact (FCI)
energy, computed after a run; *in-sample* = analysis that selects settings on the same runs it describes.

**Setup for all commands:** repository root, `source venv/bin/activate`, `export PYTHONPATH=$PWD`
(see the top-level README for installing). Folder names below are relative to this directory.

**Why some folders are force-added:** the root `.gitignore` ignores every `results/` folder (meant for new local
runs). Committed evidence lives here; the two `results/` sub-folders inside `07_realdata_n2_631g/` were added with
`git add -f`. New runs you make locally stay ignored.

| # | Experiment | Raw results | Status |
|---|---|---|---|
| 1 | Live functional runs (smoke, demo3, main3) | `01_live_functional_runs/` | done |
| 2 | 81-run error-vs-cost grid | `../data/n2_631g_fc/telemetry/grid_v1/` (+ `02_grid_v1/`) | done |
| 3 | Final analysis of the 81 runs | `03_grid_analysis_81/` | done, independently verified |
| 4 | Interim analyses (24/54/64 runs) | `04_interim_analyses_SUPERSEDED/` | superseded by 3 |
| 5 | Replay vs live, v0 (leave-one-run-out) | `05_replay_v0_81/` | done; replay biased |
| 6 | Replay b-fold validation (pre-registered criteria) | `06_replay_bfold/` | done; **failed** |
| 7 | Real hardware samples, one geometry, with two controls | `07_realdata_n2_631g/` | done; no measurable hardware advantage |
| – | Policy tuning and held-out evaluation | not run | blocked (see 6 and `docs/batch3_review.md`) |

## What the evidence establishes, in five parts
1. **The 81-run synthetic study (sections 2–3) established**, for one molecule, three bond lengths, one seed and
   synthetic samples, in-sample: the same accuracy costs up to ~20× more core-seconds depending on the settings;
   there is measurable waste (18.4% duplicate batch work, extra batches that rarely help, late iterations with
   32–60× smaller gains per core-second); an oracle could save 32–64%. No run reached chemical accuracy.
2. **The replay validation (sections 5–6) failed to establish** that the replay simulator predicts live string
   counts, cost or time: outcome C in both folds at all bond lengths; only cost ordering passed. Replay may not be
   used to tune or rank policies.
3. **The real-data validation (section 7) established** that the unchanged pipeline processes published IBM
   hardware samples end to end and reaches 0.53 mHa from FCI at one geometry (d ≈ 3.3M). The bit order of the
   data could not be verified.
4. **The controls (section 7) showed** that, in one run per condition, samples with the same electron counts but
   random orbital positions reached 0.21 mHa and reversed bit order 1.38 mHa. All three runs reached 1.6 mHa. The
   hardware vs random difference (0.31 mHa) is below the 0.5 mHa single-run threshold, so **no measurable advantage
   from the hardware sample distribution was demonstrated**; this does not show that random samples are better or
   that the hardware samples carry no information. Recovery and classical diagonalization are major contributors.
5. **Unproven:** that Goodput or any adaptive policy reduces cost at equal accuracy; any ranking of policies;
   held-out generalisation; and everything about multi-user scheduling (mutual slowdown, fairness, throughput under
   contention). None of these was run or evaluated (see "Not run" at the end).

---

## 1. Live functional runs (2026-12-11)
- **Question:** does the live runtime (own SQD stepper, worker processes, modelled QPU, fixed policy) run
  single and concurrent jobs correctly?
- **Raw results:** `01_live_functional_runs/runs/<timestamp>_<config>_fixed/` with `config.json`,
  `telemetry.jsonl`, `summary.json`; pool and FCI generation logs in `generation_logs/`.
- **Reproduce:** `python scripts/run_experiment.py configs/{smoke,demo3,main3}.toml`.
- **Results:** smoke (8 orbitals, tutorial problem): the second run (11:30) reached 0.128 mHa from FCI. The
  first run (11:28), with an identical config, stayed at 18.5 mHa because its subspace had only 11 strings per spin
  (d = 121, against 51 / d = 2601 in the second run). The cause is not recorded in the files (both runs predate the
  first commit and the pool hash is not logged); the likely explanation is a pool sampled before the
  `optimize=True` LUCJ fix, which is documented in `qcs/sampling.py`. demo3 (3 jobs, 12 orbitals, 6 cores)
  3.7 / 7.0 / 17.2 mHa, makespan 54 s; main3 (3 jobs, 16 orbitals) 9.7 / 10.9 / 35.0 mHa, makespan 116 s,
  419 core-s. Recompute any table with `python -m qcs.eval.metrics <run dir>`.
- **Establishes:** the runtime works end to end with concurrent jobs. **Does not** compare policies or measure
  how jobs slow each other down.

## 2. The 81-run grid (`grid_v1`, 2026-12-12/13)
- **Question:** do the settings change the cost of a given accuracy enough for scheduling to matter (headroom)?
- **Design:** N2/6-31G, 16 orbitals, bond lengths 1.00 / 1.30 / 2.00 Å (tuning split only) × shots
  {20k, 50k, 100k} × samples per batch b {500, 1000, 2000} × batches K {1, 2, 4}; 10 iterations; seed 11;
  1 thread per batch; one job at a time on 4 cores; synthetic samples (ffsim LUCJ, bit-flip noise p = 0.01).
- **Raw results (committed, unchanged):** `../data/n2_631g_fc/telemetry/grid_v1/` — per run `config.json`
  (settings, seed, git commit), `telemetry.jsonl` (every iteration and batch), `summary.json`; `index.jsonl`;
  two manifests (launch and restart: code, packages, host). Dataset note:
  `../data/n2_631g_fc/telemetry/grid_v1.SNAPSHOT.md`.
- **Also here:** `02_grid_v1/runner_logs/` (full runner output before and after the interruption) and
  `02_grid_v1/interrupted_attempt/` (the partial run 65 that host sleep cut off; excluded from the dataset).
- **Reproduce:** `python scripts/error_cost_grid.py configs/grid_error_cost.toml` (the original took 18.1 h of runner wall time including standby gaps; it resumes and skips finished runs; `--dry-run` lists the runs).
- **Data quality:** 15 runs contain host-standby gaps and 8 runs have slow-solve anomalies (5 overlap). Kept;
  timing uses a clock that stops in sleep; sensitivity in `03_grid_analysis_81/REPORT.md` §2.

## 3. Final analysis of the 81 runs
- **Raw outputs:** `03_grid_analysis_81/REPORT.md` (the analysis report), `modules/<name>/` (outputs of the five
  `qcs/eval` modules plus their stdout), `supplementary/` (figures fig1–fig5 and `supplementary.json`),
  `verification.json` (independent recomputation).
- **Reproduce:** commands at the end of `REPORT.md` (replace `results/sqd_analysis_81` by
  `experiments/03_grid_analysis_81`). `scripts/verify.py` was re-run on 2026-12-14 against the committed data and
  reproduced `verification.json` exactly.
- **Figures and tables:** fig1 final error by setting; fig2 iterations and diminishing returns; fig3 cost per
  iteration by (b, K); fig4 duplicate batches; fig5 error vs core-seconds. Tables are in `REPORT.md`.
- **Establishes (one seed, synthetic samples):** no run reaches chemical accuracy (best 7.61 / 5.05 / 26.32 mHa);
  error falls as a power of the subspace dimension (R² 0.89–0.97); the same accuracy costs up to ~20× more
  core-seconds depending on the setting; extra batches cost 2.2–5× and help consistently only at 1.30 Å;
  18.4% of multi-batch core-seconds go to duplicate batches; gains per core-second fall 32–60× from iteration 2
  to 10; oracle headroom 32–64% (in-sample).
- **Correction (2026-12-14):** `REPORT.md` limitation 4 originally called the samples "noiseless"; they carry
  p = 0.01 synthetic bit-flip noise. That one sentence was corrected in place (marked there); no result changed.
- **Not yet done:** Dev B has not reviewed the five analysis modules.

## 4. Interim analyses — SUPERSEDED
`04_interim_analyses_SUPERSEDED/` keeps the analyses made while the grid was running (21, 54 and 64 runs, plus an
early headroom report). They are kept only for traceability: several numbers changed on the full data
(duplicate share 13.2% → 18.4%; cost range "38×" → ~20×; one-string effect "~19 mHa" → ≥ 10.3 mHa; best errors).
`sqd_analysis_64runs/NEXT_PHASE_PLAN.md` is a plan from that time, not a result. **Never quote numbers from this
folder.** `docs/PREREGISTRATION.md` is an unapproved draft written during the grid; it did not govern any analysis.

## 5. Replay vs live, v0 (leave-one-run-out)
- **Question:** does the replay simulator reproduce the live runs?
- **Raw results:** `05_replay_v0_81/replay_v0_81.json` (per run and iteration) and `.txt` (summary);
  `tables.json`; figures `fig_error_vs_dim.{pdf,png}`, `fig_replay_vs_live.{pdf,png}`.
- **Reproduce:** `python scripts/replay_validate.py` (see its docstring) for the JSON; figures and tables with
  `make_assets.py` (usage in its docstring; regenerated `tables.json` byte-identically on 2026-12-14).
- **Result:** replay builds too few strings (0.67–0.76 of live by iteration 10), under-predicts the energy gain
  (median 1.9 / 3.1 / 12.7 mHa) and under-predicts cost (core-s ratio 0.91 down to 0.55). Close to in-sample:
  sibling runs share pool and seed.

## 6. Replay b-fold validation (2026-12-13)
- **Question:** with calibration and validation separated by batch size, does replay meet the acceptance criteria
  fixed in advance in `docs/replay_calibration_plan.md` §5?
- **Raw results:** `06_replay_bfold/PROTOCOL.md` (written and hashed before the run), `RESULTS.md`,
  `results.json`, `F1_rows.json`, `F2_rows.json`, `run.log`; script `bfold_validate.py`.
- **Reproduce (~20 s):** `python experiments/06_replay_bfold/bfold_validate.py data/n2_631g_fc/telemetry/grid_v1/runs /tmp/bfold`
- **Result: FAILED.** Outcome C ("exploratory only") in both folds at all three bond lengths: string counts (C1)
  and cost/time (C2) fail everywhere; cost *ordering* (C3, Kendall τ 0.89–1.00) passes; energy (E1) passes only
  at F1 1.00 Å. Replay therefore may not be used to tune or rank policies.

## 7. Real hardware samples, one geometry (2026-12-13)
- **Question:** can our unchanged SQD pipeline process real IBM hardware samples, and how do they differ from our
  synthetic samples?
- **Data:** public samples of Robledo-Moreno et al., N2/6-31G 16 orbitals, label 1.0 = 1.0975 Å. Source, pinned
  commit, CC-BY-4.0 licence and download script: `07_realdata_n2_631g/RESULTS.md`, `fetch_inputs.sh`.
  Raw third-party files and the 122 MB pickle are **not** committed.
- **Raw results:** `07_realdata_n2_631g/data/provenance.json` (conversion hashes and assumptions),
  `results/checks.json` (integral, geometry, weight, electron-count and bit-order checks),
  `results/run_main/` (`iterations.jsonl`, `env.json`, `summary.json`, `comparison.json`),
  `results/pilot/` and logs, including the failed first pilot attempt.
- **Result:** integrals and geometry match exactly; only 0.65% of shots have the right electron count (near
  uniform noise); bit order could not be verified from the data. The run reached 0.53 mHa from FCI at
  d ≈ 3.3M (published hardware SQD: 5.0 mHa at d ≈ 4M, different SQD version and unknown settings — not
  comparable). Subspaces were 15–17× larger and iterations ~10× more CPU than in the synthetic grid.
- **Controls (2026-12-14):** procedures fixed before the runs in `07_realdata_n2_631g/CONTROLS.md`; report in
  `CONTROLS_REPORT.md`. Control A shuffles the orbital positions within every shot (same electron counts, seed
  20261213); control B reverses the bit order. Settings, Hamiltonian and SQD seed identical to the hardware run.
  Raw results: `results/ctrlA_random/`, `results/ctrlB_reversed/`, their logs, `results/controls_comparison.json`,
  `data/controls_provenance.json`; scripts `make_controls.py`, `compare_controls.py`. The control `.npz` samples are
  derived from third-party data and not committed; `make_controls.py` regenerates them (hash-checked 2026-12-14).
- **Control result (one run each, derived error vs FCI):** hardware 0.53 mHa, matched random 0.21 mHa, reversed
  1.38 mHa; first below 1.6 mHa at iteration 7 / 4 / 9. The random control used a larger subspace (+12%) and ~15%
  more measured CPU-s. **No measurable advantage from the hardware sample distribution was demonstrated**; an
  ordering effect is not established; the original bit order remains unverified. Do not attribute the accuracy
  to the quantum samples.

## Not run (and why)
Policy tuning, the held-out evaluation, ablations and any live run of an adaptive policy. The pipeline exists
(`scripts/sweep.py`, guards, 18 sweep tests) but was deliberately not run: the 1.6 mHa selection target is
unreachable, replay failed validation, much of each tuning grid is outside recorded coverage, no held-out runs
exist, and there is no 16-orbital cost model (`scripts/profile_kp.py` was written but never run). See
`docs/batch3_review.md` and `docs/replay_calibration_plan.md`.
