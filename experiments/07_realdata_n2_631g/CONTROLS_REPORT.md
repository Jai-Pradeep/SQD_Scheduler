# Controls for the real-data run: matched random samples and reversed bit order

Date 2026-12-14. This report compares the hardware run (`RESULTS.md`, `results/run_main/`, unchanged) with two
control runs. The procedures in `CONTROLS.md` were written before either control was run and are committed unchanged.
All three runs were made in the same isolated folder outside the repository (`QCS-realdata/`, which the script
docstrings still name), with the qcs code at commit 948cf95.

## Question
Does the hardware sample distribution help SQD reach the exact energy, compared with samples that have the same
electron counts but carry no orbital-position information (A), or with the orbital order reversed (B)?

## What was changed and what was not
| | Hardware (`run_main`) | A: matched random (`ctrlA_random`) | B: reversed (`ctrlB_reversed`) |
|---|---|---|---|
| Samples | 100,000 converted hardware shots | each shot's 16 alpha and 16 beta positions shuffled independently (seed 20261213) | each 16-bit register bit-reversed (orbital i → 15 − i) |
| Kept identical | – | shot count, per-shot alpha and beta electron counts, 650 valid (5,5) shots, weights | same as A |
| Hamiltonian, settings | FCIDUMP; b = 1000, 1 batch, max_dim 2000, 10 iterations, SQD seed 11, 4 threads | identical | identical |

Checks before the runs (`data/controls_provenance.json`): all invariants above hold; B reversed twice gives the
original; A changes every shot and makes mean orbital occupations flat (alpha 0.46–0.47 per orbital, against
0.30–0.51 in the hardware data).

## Results
Energy error is *derived* against the published FCI energy (−109.10288938 Ha). Times are *measured* on our laptop
(4 threads); no QPU time is involved. One run per condition.

| | Hardware | A: matched random | B: reversed |
|---|---|---|---|
| Final error (iteration 10) | **0.53 mHa** | **0.21 mHa** | **1.38 mHa** |
| First iteration below 1.6 mHa (stays below after) | 7 | 4 | 9 |
| Final subspace d / strings per spin | 3,297,856 / 1,816 | 3,705,625 / 1,925 | 3,232,804 / 1,798 |
| Worker CPU-s, all 10 iterations | 2,677 | 3,078 (+15%) | 2,636 (−1.5%) |
| Worker CPU-s up to the first iteration below 1.6 mHa | 1,720 | 993 | 2,321 |
| Peak worker RSS | 1.07 GB | 1.14 GB | 1.04 GB |
| Distinct strings after recovery, per iteration | 93,244–93,388 | 95,916–96,027 | 91,418–91,590 |

Error by iteration (mHa):

| Iteration | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Hardware | 17.63 | 10.95 | 6.12 | 2.94 | 2.75 | 2.45 | 1.46 | 1.34 | 0.56 | 0.53 |
| A: matched random | 16.44 | 5.55 | 3.28 | 1.29 | 0.63 | 0.48 | 0.37 | 0.33 | 0.23 | 0.21 |
| B: reversed | 13.58 | 7.23 | 4.28 | 3.37 | 2.11 | 1.97 | 1.76 | 1.62 | 1.40 | 1.38 |

Source: `results/controls_comparison.json` (from `scripts/compare_controls.py`); per-iteration records in
`results/<run>/iterations.jsonl`; console logs `results/<run>.log`. Recovery mapped all strings to valid (5,5)
strings in every iteration of every run.

## Interpretation (conservative)
- All three runs reached the 1.6 mHa chemical-accuracy threshold within 10 iterations.
- In this single experiment the matched random control reached the threshold earlier (iteration 4 vs 7).
- The final hardware vs random difference is 0.31 mHa. That is below the project's 0.5 mHa threshold for
  interpreting a difference between single runs (`03_grid_analysis_81/REPORT.md`, limitation 1, written before
  the controls ran; `CONTROLS.md` itself fixed no acceptance criterion).
- **No measurable advantage from the hardware sample distribution was demonstrated.** This does **not** show that
  random samples are better, nor that the hardware samples carry no useful information: one run per condition,
  one geometry, one SQD seed.
- The random control ended with a larger subspace (+12% d) and used about 15% more CPU-s over 10 iterations.
- Reversing the bit order gave a worse final result (+0.85 mHa vs hardware), but one run per condition cannot
  establish an effect of ordering.
- The original bit ordering remains unverified (`RESULTS.md`, Checks). Control B does not verify it either.
- Configuration recovery, Hartree–Fock occupancies, carry-over and classical diagonalization over a subspace of
  3.2–3.7M determinants (17–19% of the FCI space) are important contributors to the accuracy in all three runs.

## Reproduce (from this folder, project venv active, after the steps in `RESULTS.md`)
```bash
python3 -I scripts/make_controls.py      # -> data/ctrlA_random_N2_1.0975.npz, data/ctrlB_reversed_N2_1.0975.npz, data/controls_provenance.json
export PYTHONPATH=$(git rev-parse --show-toplevel)
for c in ctrlA_random ctrlB_reversed; do  # ~20 min each, 4 threads, ~1.1 GB
  python scripts/run_sqd.py --iterations 10 --samples data/${c}_N2_1.0975.npz --out results/$c
done
python scripts/compare_controls.py       # -> results/controls_comparison.json (uses results/run_main/ as well)
```
The `.npz` sample files are derived from the third-party data and are not committed (`.gitignore` here).
On 2026-12-14 the chain fetch-hash check → `convert_samples.py` → `make_controls.py` → `compare_controls.py` was
re-run in a scratch copy of this folder: the hardware and both control `.npz` files had the recorded SHA-256
hashes, `controls_provenance.json` was identical, and `controls_comparison.json` was byte-identical. The SQD runs
themselves were not repeated.
