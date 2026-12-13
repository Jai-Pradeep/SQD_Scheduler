# Dev B, batch 3: tuning, held-out comparison, headroom and ablation (review notes)

Branch: `feat/policy-batch3`, from `main`. Push-only: no merge into `main`. This branch does not run tuning or
held-out experiments, contains no `frozen_params.json`, and ranks no policies.

> **Read this first: hypothesis H is NOT answered yet.** The code for every step exists and is tested, but the
> tuning sweep and the held-out run were **not** run, because their inputs are missing: there is no 16-orbital
> `profile_kp.csv` (so no cost model to tune with), and there is **no telemetry at all for the held-out geometries**
> (so a recorded-energy replay of them cannot run). `frozen_params.json` was deliberately not written. The one
> step real data allowed, replay vs live validation, found biases in replay that should be fixed first (section 4).

Status: `pytest -q` → see section 3. New tests: 17 in `tests/test_sweep.py`, about 13 s.

---

## 1. What was built

| File | What it does |
|---|---|
| `scripts/sweep.py` | Grids (fixed 432, goodput 648, pollux 576, cpu_adaptive 9 on tuned fixed), parallel replay runner (`multiprocessing`, one JSON line per policy × point × seed), the pre-declared selection rule, frozen-params writer, held-out runner with oracle grid and ablations, report writer. `--phase tune / heldout / report`, `--dry-run` |
| `qcs/eval/stats.py` | `bootstrap_ci` (percentile, +inf = "not reached" kept), `paired_ratio_ci`, `fmt_ci` |
| `qcs/eval/records.py` | Compact per-run record (totals, per-job errors/costs/progress curve) and cost-at-target helpers |
| `qcs/eval/oracle.py` | Per-job best fixed grid point using references; headroom = (tuned − oracle)/tuned with a seed bootstrap |
| `qcs/eval/report.py` | Held-out tables in the brief's order: headroom, results, paired ratios, ablation, λ sensitivity |
| `qcs/eval/replay_validation.py` | Leave-one-run-out replay vs live comparison (§3.2) |
| `qcs/eval/metrics.py`, `curves.py` | In-memory variants (`evaluate_summary`, `job_curves_from`, `run_point_from`) so sweeps need no run dirs; `run_point` now also returns `makespan_s` |
| `qcs/policies/goodput.py` | Ablation switches `use_novelty`, `use_batch_value`, `use_stop_rule` (+ `shots_per_iteration` for the no-novelty schedule). Defaults = the full policy, unchanged behavior |
| `scripts/plots.py` | Labels from each run's `config.json`; `--frozen` orders the legend; `equal` with several seeds per label draws median bars with 95% CI whiskers and marks misses |
| `tests/test_sweep.py` | Tiny sweep (2 points × 2 seeds) under 5 s; selection rule picks the known best (and respects λ, the fallback and failed replays); held-out refuses without frozen params and refuses a second run; real runs refuse synthetic energy; bootstrap coverage; paired ratio; oracle and headroom on known answers; each ablation switch changes only its component |
| `docs/results/replay_validation.md` | Replay vs live on the grid_v1 snapshot (24 runs) |
| `docs/results/replay_comparison.md` | Skeleton: blocked inputs, rules fixed in advance, section order. No numbers |

Not touched: Dev A's files (`fixed.py`, runtime, configs), `qcs/types.py`, `split.json`, `data/`.

## 2. Guards built into `scripts/sweep.py`

- `--phase heldout` exits if `frozen_params.json` is missing, if it came from a dry run, if the energy source or
  cost model differs from the tuning one, or if a held-out run was already recorded in it (unless `--rerun-reason`,
  which is recorded next to the run).
- Real runs (no `--dry-run`) refuse synthetic energy, a missing 16-orbital cost model, missing telemetry, and any
  workload pool without recorded telemetry (it prints the recorded d-range per pool first, as §1 asks).
- `--dry-run` writes only under `results/` (gitignored) and never to `docs/results/`.
- `frozen_params.json` holds the winners, grid sizes, λ, both seed lists, the selection rule text, the commit hash
  (+ dirty flag) and the sweep timestamp; the held-out run appends itself to it.
- A failed replay is stored as a record with its error, counts as missing every target, and is listed in the report.

## 3. How it was checked

| Check | Result |
|---|---|
| `pytest -q` (whole suite) | **88 passed, 1 deselected in 138.17 s** (the deselected test is the `heavy` real-solve test; `-m heavy` not run). Run with `PYTHONPATH=<this repo>`; `qcs` imported from this repo (checked). |
| `tests/test_sweep.py` | 17 passed, ~13 s |
| Full-size dry run of `--phase tune` (synthetic energy, all four grids × 5 seeds, 7 workers) | **Not completed, by agreement** (no tuning on this branch). A partial run was started earlier and stopped at 2,773 of about 8,300 replays: fixed 2,160 (all 432 × 5), cpu_adaptive 45 (all 9 × 5), goodput 568 of 3,240, pollux 0 of 2,880. **0 failed replays.** To build cpu_adaptive's grid, the run picked a synthetic fixed winner in memory; that pick was not saved, reported or used. No `frozen_params.json` was written. The records are under `results/` (gitignored) and are not evidence about any policy. |
| Replay vs live, leave-one-run-out, 24 live runs × 5 replay seeds | done, `docs/results/replay_validation.md` |

**Venv note (affects how you run the tests):** the venv at `Desktop\SQD_Scheduler\venv` has `qcs` installed in
editable mode from the **Desktop** clone, not from this one. Under `pytest`, `qcs` was imported from that older copy:
on a clean `main`, this produced 2 false failures in `tests/test_fixed_policy.py` (Dev A's fix wasn't in the Desktop
copy). Every result in this note was run with `PYTHONPATH=<this repo>`. Either reinstall (`pip install -e .` from this
clone) or set `PYTHONPATH`. The full suite took 2–12 min here (the venv is on `/mnt/c`; the last run took 138 s).

## 4. Findings

1. **Replay vs live disagrees in ways that depend on K and on shots** (`docs/results/replay_validation.md`):
   - subspaces grow too little across iterations (last iteration: median 0.79×, down to 0.66× at 20k shots), so
     replay errors are too high (median +2.9 mHa, up to +26 mHa on N2_2.00 at 20k shots). Likely cause: the proxy
     ignores configuration recovery. Biases **toward shot-hungry** settings;
   - extra batches get no energy credit in replay (live K = 1/2/4: 11.5/10.5/8.5 mHa; replay 12.7/12.8/12.8 on
     N2_1.30 at 50k shots). Biases **against batch-heavy** settings, including goodput's batch component;
   - concurrent batches are cheaper in replay than live (core-s 0.88× at K = 1, 0.68× at K = 4: no contention term).
     Biases **toward batch-heavy** settings on cost.
   A ranking from replay today would carry these biases in unknown net direction. They were not "fixed" here,
   because each fix changes every policy's replay and needs your decision (section 5).
2. **No live run reaches chemical accuracy.** The best of 24 tuning runs is 8.5 mHa; N2_2.00 stays at 30–46 mHa
   (b = 500, up to 100k shots, 10 iterations). If b = 1000/2000 doesn't change that, the selection rule falls back to
   "lowest median mean error" for every policy, and "cost at 1.6 mHa" will be "not reached" everywhere. The
   equal-error comparison (worst final error among policies) still works.
3. **First-iteration warm-up is small at 16 orbitals** (about 0.4–1.4 s against 5–13 s solves), so no
   `first_iteration_extra_s` was added.
4. **`fixed.py` edge cases are fixed** by Dev A (`9a8ba0c`); their tests pass against this repo's code.
5. **The telemetry covers d = 22k–153k, b = 500 only, tuning pools only.** Policies that use b = 1000/2000 or more
   shots would be replayed on a curve held flat beyond 153k, getting no credit for larger subspaces.
6. **Dry-run mechanics (synthetic energy only; says nothing about policies):** the 2,773 replays above covered
   every fixed and cpu_adaptive grid point and part of goodput's grid with 0 crashes or error records. Pollux's grid
   and the full selection/frozen-file path were not exercised at full size; the tiny sweep in `tests/test_sweep.py`
   covers them.

**Evidence type.** Real (recorded live telemetry): replay vs live validation (finding 1), findings 2, 3 and 5.
Synthetic: the dry run (finding 6) and the sweep tests. No result here compares or ranks policies.

**Which validation tool is canonical:** not decided yet. `qcs/eval/replay_validation.py` (this branch) does
leave-one-run-out validation over 5 replay seeds. Dev A's `scripts/replay_validate.py` (v0) is not in this clone or on
any fetched branch, so the two have not been compared. Agree on one before using either result for tuning.

## 5. Decisions needed

1. **Stopping rule 2 with patience** (batch 1). Unchanged; if you confirm it, PROBLEM.md §5 (shared) needs updating:
   tell Dev A.
2. **QPU latency in goodput's shot rule:** (a) only tune `shot_growth`/`min_new_strings` (what the grid does now),
   or (b) add PROBLEM.md's λ·QPU-seconds term to the shot rule. Not implemented: decide first, then test on tuning
   only.
3. **Replay fidelity before tuning:** which of the three biases in finding 1 to fix (recovery-aware subspace proxy;
   an energy model with a K/carry-over term; a contention factor fitted from grid_v1), using tuning data only.
4. **What to ask Dev A for:** `profile_kp.csv`; the rest of grid_v1 (b = 1000/2000, 100k × K = 4); **held-out
   telemetry** (at least `fixed` at a few b and shot levels on N2_0.90/1.10/1.60, which is evaluation data for replay
   curves, not tuning); more than one live seed; the live main3 `goodput` vs `fixed` runs.

## 6. Then, to finish batch 3

```
python scripts/fit_models.py --profile data/n2_631g_fc/profile_kp.csv --split data/n2_631g_fc/split.json \
    --out data/n2_631g_fc/cost_model.json
python -m qcs.eval.replay_validation <all 16-orbital live run dirs> --out docs/results/replay_validation.md
python scripts/sweep.py --phase tune    --telemetry <all 16-orbital live run dirs>   # writes frozen_params.json
python scripts/sweep.py --phase heldout --telemetry <all 16-orbital live run dirs>   # ONCE
python scripts/plots.py ...   # commands listed in docs/results/replay_comparison.md
```
Then fill `docs/results/replay_comparison.md` from `replay_comparison.tables.md`, headroom first, whichever way it
comes out.

## 7. Suggested commits

`feat(eval): bootstrap stats, sweep records, oracle/headroom, held-out report` /
`feat(eval): leave-one-run-out replay validation` /
`feat(policy): goodput ablation switches` /
`feat(scripts): sweep runner with selection rule and held-out guards; seeds and CIs in plots` /
`test: sweep, selection, guards, stats, oracle, ablation switches` /
`docs: batch 3 review notes, replay validation, comparison skeleton`.
Keep `results/` out (gitignored).
