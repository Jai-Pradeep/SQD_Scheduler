# SQD behaviour on n2_631g_fc: research analysis (64/81 grid runs, seed 11)

Labels: **[measured]** classical wall/CPU time, strings, dims, energies from telemetry; **[modeled]** QPU time;
**[derived]** computed from measured data (errors vs FCI use `e_ref`, read only in `qcs/eval/`);
**[offline]** exact offline rebuild or simulation of a step, no SQD solve; **[hypothesis]** not yet tested.

## 1. Questions
1. Is subspace *quantity* (strings, dim) or *quality* (which strings) what sets the error?
2. What does configuration recovery actually do, and is N2 2.00 Å special?
3. How do error, runtime and core-seconds relate; can the same accuracy be bought at very different cost?
4. Which knobs (shots, b, K, iterations) matter, per geometry, on the full grid (not only b=500)?

## 2. Data and method
- grid_v1: N2 1.00 / 1.30 / 2.00 Å (tuning split only), shots {20k,50k,100k} × b {500,1000,2000} × K {1,2,4},
  10 iterations, 1 thread/batch, seed 11. 64 runs complete, 0 failed. b=2000 covers only 20k shots
  for all geometries plus 1 cell at 50k.
- Iteration 0 rebuilt exactly offline (`SQDJob.prepare`, same seed) for 64/64 runs, 0 dim mismatches,
  giving the actual CI-string sets. Later iterations depend on solver occupancies and carryover, which
  telemetry does not record, so they cannot be rebuilt.
- Recovery: read from qiskit-addon-sqd 0.14.1 source; offline recovery passes on 50k-shot pools
  (5 seeds, HF occupancies vs sample-derived occupancies). No SQD solves were run.
- Code: `qcs/eval/sqd_behaviour.py` (uncommitted). Output: `results/sqd_analysis/`.

## 3. Observations

### 3.1 Size explains most of the error, but not all of it
- Per geometry, log(error) against log(dim) [derived]: R² 0.84 (1.00), 0.87 (1.30), 0.74 (2.00).
  Typical residual factor 1.06–1.15. Fig. A: iteration 1 and 2 points lie on the same curve as later iterations.
- Within one iteration, comparing batch pairs [derived]: the larger subspace has lower energy in
  only 57/105 pairs; higher coverage of valid shots wins in 50/105. Coverage is about 0.99–1.0 everywhere,
  so it does not discriminate. Excitation level and recovered-only fraction have inconsistent signs.
- **The quality effect at 2.00 Å.** Fig. B, iteration-1 batches [offline + derived]:
  - Alpha/beta string 227 = orbitals 2,3,4 → 5,6,7 (3σg, 1πu, 1πu → 1πg, 1πg, 3σu), the
    bond-breaking triple excitation.
  - It is present in every 49–58 mHa batch and absent from every 69–70 mHa batch, at the same size
    (156–173 strings). About **19 mHa from one string**.
  - In the circuit samples it is very rare: 0/1, 1/2 and 3/4 alpha/beta occurrences in the 20k, 50k
    and 100k pools [measured].
  - Strings with ≥3 excited electrons make up 0.03–0.04% of samples at 2.00 Å, versus 1.3% at 1.30 Å [measured].

### 3.2 Configuration recovery
- **Established (source code).** Recovery keeps valid bitstrings unchanged. It flips bits of
  wrong-Hamming-weight strings, with probability set by occupancies.
  - With the iteration-0 HF occupancies (exactly 0 or 1), adding an electron to a virtual orbital or
    removing one from an occupied orbital has probability 0. So the first recovery cannot create
    excitations; it pulls noisy strings toward HF.
  - Recovery is re-randomized every iteration.
- **Offline, 50k shots [offline].**
  - One recovery pass yields 65 / 174 / 43 strings not present in the valid shots (1.00 / 1.30 / 2.00 Å).
    They carry 0.1–0.85% of probability mass and have mean excitation 2.1–2.4.
  - Five re-randomized passes give about 2× the new strings of one pass. Recovery is therefore a
    **continuing source of new strings each iteration**.
  - This explains why Dev B's replay proxy, which has no recovery, undercounts strings by 13–33% by
    iteration 10 and runs flat.
  - At iteration 0, 11–16% of each subspace's strings (median) come only from recovery [offline].
- **Is 2.00 Å special?** Yes, but on the sample side.
  - The samples are the most HF-like of the three geometries [measured]: Σ min(n, 1−n) = 0.66,
    against 1.27 at 1.00 Å and 3.62 at 1.30 Å; HOMO occupancy 0.93.
  - [hypothesis] The CCSD-initialized LUCJ circuit (n_reps=1) poorly represents the stretched bond.
    CCSD is known to be unreliable there. This sets the error floor by starving the sampler of key
    determinants. This has not been tested.
- **Correction to my earlier statement.** I said the large iteration 0→1 gain at 2.00 Å was linked to
  recovery switching away from HF occupancies. The data does not support this as a general effect:
  - The median 0→1 jump at 2.00 Å is 2.4 mHa (range 1.35–24.1).
  - Jumps above 8 mHa occur only at b=500. Medians by b = 500 / 1000 / 2000 are 8.2 / 2.4 / 1.5 mHa.
  - Iteration-1 points fall on the iteration-0 size curve (residual factor 0.91–1.08).

  The big jumps are better explained by a small b=500 subspace that happens to miss or contain a key
  string such as 227. The role of solver occupancies is untested, because they are not logged.
- **Observability from telemetry.** Strings and dims are logged; occupancies, the string sets and
  carryover are not. So recovery's contribution cannot be separated from telemetry alone.

### 3.3 Error versus cost
- **Per iteration [measured, medians].** Wall time and core-seconds:

  | b, K | Wall (s) | Core-s |
  |---|---|---|
  | b500 K1 | 13.4 | 12.8 |
  | b500 K4 | 17.1 | 62.9 |
  | b1000 K1 | 20.9 | 20.2 |
  | b1000 K4 | 24.6 | 93.9 |

  Prep is 1.4–3.7% of wall time. Batch runtime imbalance is 1.00–1.02.
- **Batch spread** (max−min batch energy) within an iteration [derived]. It is large only at iteration 1:

  | Geometry | Iteration 1, median (p90) | Later iterations, median |
  |---|---|---|
  | 1.00 Å | 1.65 (2.4) mHa | 0.07 mHa |
  | 1.30 Å | 4.87 (17.7) mHa | 0.21 mHa |
  | 2.00 Å | 0.46 (18.5) mHa | ~0 |

  The losing batches use 50% (K=2) and 75% (K=4) of solve core-seconds [derived]. So **K>1 buys
  diversity mainly at the first solve**.
- **Improvement per core-second** (Fig. C) falls by about 50–100× from iteration 2 to iteration 9–10 [derived].
- **Same accuracy, different cost [derived]:**
  - 1.30 Å to 12.4 mHa: 12 / 115 / 453 core-s (min / median / max across runs that reach it). That is a
    ~38× range.
  - 2.00 Å to 31.7 mHa: only 5 of 21 runs reach it; the cheapest costs 117 core-s.
- QPU time is [modeled] at 2 s + 0.2 ms/shot, so 6–22 s per job. This is small next to the classical time.
  It does not affect the classical conclusions.

### 3.4 Sensitivity at t=10, by geometry [derived; one seed]

| | Shots effect | K effect | b effect | Iterations 1→10 |
|---|---|---|---|---|
| 2.00 Å | 14.8 / 19.4 mHa (b500 / b1000) | ≤2.1 mHa | 1.3 mHa (b saturates at 20k) | 8.1 mHa |
| 1.00 Å | 5.3–6.8 mHa | 0.2–1.1 mHa | 0.7 mHa (b partial) | 3.9 mHa |
| 1.30 Å | 1.3–1.7 mHa, non-monotone | 1.5–1.6 mHa | 3.6 mHa (3 cells) | 7.7 mHa |

b stops mattering once the number of distinct configurations is below b (seen at 20k shots).
**The dominant knob differs by geometry**: shots at 2.00 and 1.00 Å; b, K and iterations at 1.30 Å.

## 4. Limitations
- One seed. The per-geometry differences of 1–2 mHa are within plausible seed noise, which is not measured.
- One molecule, three geometries. b=2000 is partial and confounded with 20k shots. 17 runs are outstanding.
- Later-iteration subspaces, solver occupancies and carryover are not logged. Claims about iterations ≥1
  rest on dims and energies only.
- The "key string" result is one geometry and one iteration. It shows *that* a determinant can matter
  this much, not how often this happens.
- At 2.00 Å the sample-occupancy recovery proxy is near HF, so it cannot show what solver occupancies would do.
- The pools use modeled bit-flip noise (p_flip=0.01) on statevector samples, not hardware.

## 5. Implications for SQD-Goodput
- **Supported.** Settings matter: there is a ~38× cost range at equal accuracy. Which knob matters
  depends on geometry. K>1 is wasteful after iteration 1. Marginal gain per core-second decays steeply.
  So a scheduler has real decisions to make.
- **Weakened.** The largest accuracy effects come from *which* determinants the sampler produces
  (state preparation plus recovery), not from throughput.
  - At 2.00 Å, no scheduling choice in the grid reaches the error that one rare string unlocks, short
    of buying many more shots.
  - Earlier results point the same way. Shared-vs-oracle budget gains are only 1–8%. The observable
    stopping rule failed at 6 of 7 targets. Leave-one-out per-geometry tuning often misses.
  - A goodput policy built on string-yield models (Good–Toulmin on raw shots) also misses
    recovery-generated strings by design.
- The hypothesis is kept as stated in the docs. The evidence so far favours a narrower claim:
  *cheap, observable policies (stop K>1 after iteration 1, b matched to distinct-configuration count,
  diminishing-return stopping) cut cost without losing accuracy.* The claim that a goodput scheduler
  improves accuracy per unit cost in general is not supported.

## 6. Recommended next steps (none started; each needs approval)
1. **Seed replicates** (~24 runs, after the grid). Without them, no per-geometry or knob effect below
   ~2 mHa can be called real.
2. **Telemetry additions** (Dev A runtime, no new solves needed to implement): log solver occupancies
   per iteration, a hash or list of the CI strings, the carryover size and the recovered-only count.
   This makes recovery observable and lets Dev B calibrate replay.
3. **Small ablation** (needs solves, ~12 runs at 2.00 and 1.30 Å): iteration-1 recovery with HF vs
   solver occupancies; carryover on vs off; recovery re-randomized vs frozen. This tests the hypotheses in §3.2.
4. **State-preparation check at 2.00 Å** (offline, no SQD): key-string probability and fractional
   occupancy for n_reps 1 vs 2, or with optimized LUCJ parameters. This decides whether the floor
   is upstream of the scheduler.
5. **Then** test the narrow, observable policy in tier 3 against the best shared fixed setting.
   Report the oracle only as an offline upper bound.
