# Dev B, batch 2: replay simulator and evaluation (review notes)

Branch: `feat/policy-models`, on top of batch 1 (see `docs/batch1_review.md`). **Nothing is committed.**

Status: `pytest -q` passes, 68 passed (48 from before + 20 new) and 1 heavy test deselected. The new replay and
eval tests take about 5 s in total. One of them imports the real SQD stepper, which costs about 40 s on a cold
start from `/mnt/c`, but the existing tests import it anyway, so the full suite pays it once.

> **Read this first:** there is still no 16-orbital telemetry from Dev A. Every replay of `main3` below uses
> **synthetic energy curves**, so its numbers test the mechanics only. They are **not results**, and no
> conclusion about which policy is better may be drawn from them.

---

## 1. What was built

| File | Lines | What it does |
|---|---|---|
| `qcs/sim/pool.py` | ~110 | Loads shot pools with numpy only; computes string statistics (same numbers as the live stepper); stands in for a batch's subspace size |
| `qcs/sim/energy.py` | ~135 | Energy sources: `RecordedCurve` (from live telemetry) and `SyntheticCurve` (for tests until telemetry exists) |
| `qcs/sim/replay.py` | ~395 | The discrete-event replay loop: same Policy API, same validation and same output format as `qcs/runtime.py`; also `load_config` and `run_alone` |
| `qcs/eval/curves.py` | ~150 | Progress curves, cost to reach an error, cost at equal error, Pareto front, slowdown, core timeline |
| `qcs/eval/metrics.py` | edited | Supports synthetic limits, labels replay runs, adds p95 JCT and QPU wait to the totals |
| `scripts/replay.py` | ~75 | Command line: replay any config, policy and seed; `--alone` adds slowdown |
| `scripts/plots.py` | ~170 | Pareto plot, cost-at-equal-error bars, core-allocation timeline (PNG) |
| `tests/test_replay.py` | ~165 | 15 replay tests, including the required "replay of `fixed` matches a recorded run" |
| `tests/test_eval.py` | ~85 | 5 evaluation tests on hand-written runs with exact numbers |
| `tests/data/replay_fixture_sto6g/` | 20 KB | A recorded **live** run used as the replay fixture (hostname blanked) |

Not touched: Dev A's files, `qcs/types.py`, `split.json`. `qcs/quantum.ModeledQPU` is imported, not copied.

---

## 2. The code, briefly

### `qcs/sim/replay.py`: the simulator
It mirrors the live runtime decision for decision, but advances a virtual clock instead of waiting:
- **Events.** Job arrivals, QPU completions (the shots become available) and batch completions (cores are released
  per batch). An iteration is recorded when its last batch finishes.
- **When the policy is asked.** Only after something changes, and only for READY jobs, as in the live loop.
- **Same checks.** Too many cores, too much memory, an action for a job that isn't ready, a solve without shots,
  and deadlock all raise `PolicyError`.
- **Prep blocks the loop.** Recovery and subsampling run inside the runtime process in the live system. So while
  an iteration is being launched, the virtual clock advances by `prep_s`, which delays any later launches in the
  same decision.
- **What is modeled instead of run:**
  - subspace size, from the stand-in in `pool.py`;
  - energies, from a curve in `energy.py`;
  - solve time, `scale·d^α·(s + (1−s)/p)` with lognormal noise;
  - per-batch overhead and prep time;
  - memory, from the cost model.
- **Output.** The same `telemetry.jsonl` and `summary.json` as a live run, plus `mode: "replay"` and
  `classical_times: "MODELED (replay)"`. A synthetic replay also records each job's `synthetic_limit`.
- **`run_alone`** replays each job alone, so slowdown = shared JCT / alone JCT can be computed.

### `qcs/sim/pool.py`
- **`string_stats`** produces the same `n_1..n_10` and distinct counts the live stepper gives policies. A test
  compares the two directly.
- **`SubspaceProxy`** decides how big a batch's subspace is:
  1. it keeps only valid shots;
  2. it draws b distinct configurations, weighted by how often each was seen;
  3. the batch's strings are the union of the drawn alpha and beta strings, plus the strings carried over from
     the previous iteration's chosen batch;
  4. d = strings².
- **Calibration.** On the 8-orbital fixture, iteration 0 gives 38.5 / 46.2 strings against 38 / 45.5 recorded.
  Iterations 1–2 also match, within 1–2 strings, but only when the **whole** chosen batch is carried over, so
  that's the default (`carry_frac = 1`).

### `qcs/sim/energy.py`
- **`RecordedCurve`** fits energy against log d from every recorded batch of that pool. The fit is forced to be
  non-increasing (a bigger subspace never gives a higher energy) and is held flat beyond the largest recorded d,
  so replay never invents improvement it hasn't seen. From the same telemetry it also takes the batch noise σ,
  the pool's solve-time scale, the per-batch overhead and the prep time.
- **`SyntheticCurve`** is a made-up shape for tests: `error = a·(d/10⁴)^(−β)·(1 + c·γ^t)`. Its limit is a
  number chosen here, not a reference energy.

### `qcs/eval/curves.py`
- **`job_curves`**: one point per iteration, with cumulative allocated core-seconds, cumulative modeled QPU
  seconds (every request *submitted* before the iteration ended, i.e. paid for), shots, and the error so far.
- **`cost_to_reach`**: the cost at which a job's error first reaches a target, interpolated against log(error).
- **`equal_error_table`**: for each job, the target is the worst final error among the runs (so every run reached
  it), or a fixed target such as 1.6 mHa. The table gives each run's cost to get there.
- **`pareto_front`**, **`slowdown`**, **`timeline`** (one bar per iteration: K × p cores) and **`run_point`**
  (the totals one point on a Pareto plot needs).
- **References.** Errors use FCI references for live runs and recorded replays, and the synthetic limit for
  synthetic replays. Only `qcs/eval` reads reference files, so the leakage test still passes.

### `scripts/plots.py`
Every figure's title says whether classical time was measured or modeled, and whether errors are against FCI or a
synthetic limit. Each policy keeps one color (`goodput` blue, `fixed` gray, `cpu_adaptive` orange, `pollux` aqua)
and has its own marker shape.

---

## 3. How to use it

```
python scripts/replay.py configs/main3.toml --policy goodput --seed 0 --alone
python scripts/replay.py configs/main3.toml --policy goodput --energy recorded --telemetry results/<live run dir>
python scripts/plots.py pareto   results/*_replay_s* --out docs/results/pareto.png
python scripts/plots.py equal    results/<run A> results/<run B> --out docs/results/equal.png [--target 1.6]
python scripts/plots.py timeline results/<run> --out docs/results/timeline.png
```

An optional `[replay]` section in a config sets the replay parameters: `seed`, `energy`, `telemetry`,
`time_noise`, `overhead_s`, `prep_s`, `carry_frac`, `synthetic = {...}`, and per-pool overrides such as
`pools.N2_2_00.scale_factor`.

---

## 4. How it was checked

| Check | Result |
|---|---|
| **Replay of the recorded `fixed` run** (required test) | Same iterations (3, 3), same shots (30k, 30k), identical modeled QPU service and wait, best energies equal within 0.1 mHa, same summary keys and telemetry line types |
| Replay timing vs the live recording (iterations after the first) | Within 35% per iteration |
| String statistics vs the live stepper | Identical |
| Subspace size vs recorded | Iteration 0 within 2 strings (a test). Iterations 1–2 within 1–2 strings with full carry-over |
| Validation | A policy that oversubscribes cores, one that does nothing (deadlock) and one that solves without shots all raise `PolicyError`, as in the runtime |
| Determinism | Same seed gives an identical summary; a different seed gives a different one |
| Every policy on synthetic `main3` | All four finish (`policy_stop`), and their output evaluates cleanly |
| Eval math | Exact checks of the cost interpolation, equal-error target, Pareto front, slowdown, timeline and p95 |
| Figures | Rendered and inspected (Pareto, equal-error bars, timeline); the bar-chart legend was fixed after inspection |
| Speed | One replay of `main3` takes 0.1–0.4 s (in-process), against minutes live |

---

## 5. Findings (please read)

1. **Replay leaves out the live first-iteration warm-up.** In the fixture, the first iteration's batches each
   held their cores for about 1.3 s against solves of about 0.15 s. Later batches show only 0.35–0.5 s of overhead.
   So replay JCTs come out shorter than live (job a: 3.2 s vs 4.1 s), and so do core-seconds (job a: 3.2 vs 4.6).
   This is a one-time cost per job. It is documented in the test rather than tuned away, because it shifts all
   policies' costs alike. It can be modeled once 16-orbital telemetry shows how big it is there.
2. **Per-batch overhead is big at small sizes.** Each batch keeps its cores 0.35–0.5 s longer than its measured
   solve (worker and inter-process cost), but the cost model only predicts the solve. For 16-orbital solves
   (2–9 s) this matters less, but it biases thread decisions at small d. Replay models it; the policies don't yet.
3. **Prefetching shots can leave cores idle.** Under the contract in `types.py`, a job is READY only when
   *everything* it started has finished. When `goodput` requests shots together with a solve and the QPU takes
   longer (main3: 2 s overhead + 2 s per 10k shots), the job waits for the shots before its next iteration. The
   timeline figure shows these gaps. `goodput`'s shot rule ignores QPU latency (PROBLEM.md's utility has a
   λ·QPU-seconds term that isn't used yet). Options for batch 3: tune `shot_growth` / `min_new_strings` on the
   tuning split, or charge QPU time in the shot rule. **Your call**; I didn't change the policy on synthetic
   evidence.
4. **The synthetic replays are not a fair comparison yet.** `fixed` used `main3`'s settings (+10k shots per
   iteration), while `cpu_adaptive` and `pollux` used their own defaults (no extra shots for `cpu_adaptive`). Batch
   3 needs `[policy_params.<name>]` entries that give the baselines the same shots, K and b as `fixed`. In these
   synthetic runs `fixed` came out cheapest, which says nothing about real SQD.
5. **Replay can't test the batch model.** Replay draws batch energies as curve + independent Gaussian noise, the
   same assumption `goodput` uses to value extra batches. Only live runs can check whether extra batches pay.
   Replay also makes energy depend on d alone.
6. **A small difference from the live loop (Dev A's runtime).** If a policy stops one job and gives the others
   nothing, the live loop asks again only after the next event, so it can idle until `max_wall_s`. Replay asks
   again immediately and raises a deadlock error if the policy still does nothing. None of our policies does
   this, so it's just a note.

## 6. Still to be validated (needs Dev A's data)

- Recorded-curve replay on 16-orbital telemetry. The code path is tested, but only on the 8-orbital fixture,
  whose subspaces are below the cost model's 10k-dimension calibration threshold.
- The subspace stand-in on 16 orbitals. It ignores recovery of invalid shots (73% of 16-orbital shots are valid),
  so it may underestimate subspace size there. Compare it against recorded `batch_strings`.
- The default replay overhead (0.4 s) and prep time (0.1 s) come from the 8-orbital fixture.

## 7. Notes for you

- **A commit with references for 1.60 and 2.00 exists on `origin/foundation` (`8f7b0df`) but not on `main`.**
  Batch 3's held-out evaluation needs the 1.60 one. Ask Dev A to merge it into `main`.
- Fetching from GitHub failed here with an SSL certificate error. That's local network or certificate setup, not
  the repo.
- `"Batch 1.zip"` is in the repo folder and untracked. Keep it out of commits (or add it to `.gitignore`).
- Suggested commits:
  `feat: replay simulator (qcs/sim)` / `feat: eval curves, equal-error cost, pareto, timeline` /
  `feat: replay and plots scripts` / `test: replay and eval tests with recorded sto6g fixture` /
  `docs: batch 2 review notes`.
