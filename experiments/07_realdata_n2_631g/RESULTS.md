# One-geometry real-data validation: N2/6-31G hardware samples, label 1.0 (1.0975 Å)

Date 2026-12-13. Approved plan executed as written, except where noted under "Deviations".

> **Update 2026-12-14:** the two control runs (matched random samples, reversed bit order) are done; see
> [`CONTROLS_REPORT.md`](CONTROLS_REPORT.md). Result: no measurable advantage from the hardware sample distribution
> was demonstrated. The text below is the original report of the hardware run and is unchanged.
The run was made in an isolated folder outside the repository with the qcs code at commit 948cf95. The SQD core
(`qcs/sqd_step.py`, `worker.py`, `sampling.py`, `problems.py`) is byte-identical on `main` after the 2026-12-13
integration. This folder is the committed copy of that work; paths below are relative to this folder.

## Data source and licence
Public data of Robledo-Moreno et al. (arXiv:2405.05068): https://github.com/jrm874/sqd_data_repository, commit
`865bd762d3f96ee79bb362eb3dd46951b48b426e`. The GitHub repository has no licence file; its Zenodo archive
(https://doi.org/10.5281/zenodo.15324153) is **CC-BY-4.0**. The raw files and the derived sample `.npz` are not
committed (see `.gitignore` here); `fetch_inputs.sh` downloads the pinned files and verifies their git blob hashes.

## Reproduce (from this folder, project venv active)
```bash
./fetch_inputs.sh                                                   # ~33 MB into downloads/, hash-checked
python3 -I scripts/convert_samples.py downloads/experiment_data_N2_6-31G.zip data/hw_N2_1.0975.npz data/provenance.json
export PYTHONPATH=$(git rev-parse --show-toplevel)
python scripts/checks.py                                            # -> results/checks.json (~1 min)
python scripts/run_sqd.py --iterations 10 --out results/run_repro   # ~20 min, 4 threads, ~1 GB
python scripts/compare.py run_repro                                 # -> results/run_repro/comparison.json
```
Conversion never unpickles the source (opcode parse; assumptions in `data/provenance.json`). Re-running the conversion
and checks on 2026-12-14 from the committed copy reproduced every sample-derived value exactly; the PySCF rebuild
differed only in the last floating-point digits (~1e-13 Ha), and the provenance `output` field records the path used.
`results/pilot_attempt1_failed.log` had the local home path replaced by `<projects>/`; no other committed output was
edited.

## Checks
| Check | Result |
|---|---|
| FCIDUMP HF-determinant energy vs published RHF (−108.86777368) | equal to 4e-9 Ha |
| Independent PySCF build (our `build_problem`, 6-31G, 2 frozen core) at 1.0975135 Å | RHF equal to 4e-9 Ha; ecore to 6e-9 Ha; h1 to 2e-7 → label 1.0 = 1.0975 Å, integrals consistent |
| Weights | sum 0.99999 per entry, no negatives, all 100,000 strings distinct, count = 1 each (rounding residual mean 1e-4, max 0.20) |
| Electron count | 650 / 100,000 shots (0.65%) have (5,5); uniform random 32-bit strings would give 0.44% |
| Bit order | **Not verifiable from the data.** Valid shots show no Hartree–Fock signal (HF string 0 times; occupation 0.34 for orbitals 0–4 vs 0.35 for 11–15). The Qiskit/ffsim convention is assumed, not confirmed. |

## Run (existing `SQDJob` + `run_solve`, unmodified)
100,000 shots, samples_per_batch 1000, 1 batch, max_dim 2000 strings/spin, 10 iterations, seed 11, 4 threads on
cores 0, 2, 4, 6. qiskit-addon-sqd 0.14.1, PySCF 2.15.0. Times MEASURED locally; no QPU time involved.

| it | strings/spin | d | carry in→out | recovered unique | best E (Ha) | err vs FCI (mHa) | solve s | CPU s | prep s | peak RSS MB |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1190 | 1,416,100 | 0→557 | 93,244 | −109.085260 | 17.63 | 36.0 | 135.8 | 21.3 | 607 |
| 2 | 1415 | 2,002,225 | 557→825 | 93,269 | −109.091938 | 10.95 | 50.7 | 191.9 | 20.4 | 749 |
| 3 | 1567 | 2,455,489 | 825→966 | 93,250 | −109.096765 | 6.12 | 65.6 | 243.0 | 21.8 | 840 |
| 4 | 1644 | 2,702,736 | 966→1049 | 93,388 | −109.099951 | 2.94 | 71.5 | 267.4 | 19.8 | 871 |
| 5 | 1693 | 2,866,249 | 1049→1097 | 93,308 | −109.100136 | 2.75 | 75.3 | 280.3 | 17.3 | 921 |
| 6 | 1739 | 3,024,121 | 1097→1148 | 93,354 | −109.100438 | 2.45 | 77.7 | 291.1 | 19.4 | 998 |
| 7 | 1782 | 3,175,524 | 1148→1182 | 93,248 | −109.101427 | 1.46 | 82.4 | 310.2 | 19.5 | 973 |
| 8 | 1824 | 3,326,976 | 1182→1200 | 93,349 | −109.101549 | 1.34 | 84.5 | 315.0 | 21.2 | 1065 |
| 9 | 1827 | 3,337,929 | 1200→1219 | 93,329 | −109.102326 | 0.56 | 84.3 | 314.9 | 20.3 | 1009 |
| 10 | 1816 | 3,297,856 | 1219→1236 | 93,273 | −109.102362 | 0.53 | 87.0 | 327.0 | 19.1 | 1057 |

- Recovery: every iteration maps all 100,000 raw strings (650 valid) to (5,5) strings; identical corrected strings are
  merged by the library, leaving 93,244–93,388 distinct strings, all valid. Per-row change statistics are not
  available (the library returns merged output).
- The 2000-string cap never bound (strings before cap = after cap).
- Totals: solve 715 s, worker CPU 2,677 s, prep 200 s, peak worker RSS 1.07 GB. Iteration 1 identical to the pilot.

## Comparison with the published results (evaluation only)
| | Energy (Ha) | Error vs FCI (mHa) |
|---|---|---|
| Published FCI | −109.10288938 | 0 |
| **This run** (d ≈ 3.3M, 10 iterations) | −109.10236153 | **0.53** |
| Published hardware SQD (d ≈ 4M, qiskit-addon-sqd 0.1.0, settings not published) | −109.09789029 | 5.00 |
| Published noiseless LUCJ SQD (settings not published) | −109.09687557 | 6.01 |

Our run is 4.5 mHa lower than the published hardware value. This is NOT a like-for-like comparison: different SQD
version (0.1.0 vs 0.14.1; carry-over and recovery code differ), unknown published batch size, batch count, iteration
count and seeds, and our d is smaller. The difference must not be read as our pipeline being "better".

## Hardware vs our synthetic workload (qualitative; different geometry and integrals)
Synthetic grid run N2 1.00 Å, 100k shots, b=1000, K=1 (p=0.01 bit flips): valid shots 73.4%; 286→473 strings/spin;
d 82k→224k; solves 11–26 s on 1 thread; energy gain 6.8 mHa over 10 iterations.
Hardware: valid 0.65%; 1190→1816 strings/spin; d 1.4M→3.3M (15–17× larger); 36–87 s on 4 threads (136–327 CPU s per
iteration, about 10× the synthetic core-seconds); gain 17.1 mHa.

## What this shows and does not show
- Shows: the existing pipeline processes real hardware samples end to end, deterministically, with recovery producing
  only valid configurations and memory far below limits.
- Does not show that the hardware samples carry useful information: they are close to uniform. The accuracy may come
  mainly from recovery, Hartree–Fock occupancies and carry-over over a large subspace (17% of FCI). A uniform-sample
  control run with identical settings is needed before attributing anything to the quantum samples.
- Bit order is unverified (no chemical signal to check against).
- One geometry, one seed, one setting. No policy was run or evaluated.

## Deviations from the approved plan
- Per-row recovery change / Hamming statistics: not available (library merges output); merged-count reported instead.
- First pilot attempt crashed before any SQD work (`qiskit_addon_sqd.__version__` missing); fixed to use package
  metadata; log kept as `results/pilot_attempt1_failed.log`.
- Integrals are not stored in the samples .npz; they are read directly from the pinned FCIDUMP.
