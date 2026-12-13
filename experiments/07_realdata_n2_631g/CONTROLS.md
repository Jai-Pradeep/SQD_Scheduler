# Control experiments: exact procedures (written before either control was run)

Source for both: `data/hw_N2_1.0975.npz` (the converted hardware samples, 100,000 shots, each string count 1).
Representation: each shot is an (alpha, beta) pair of 16-bit integers; bit i of `alpha` = alpha orbital i, bit i of
`beta` = beta orbital i (the convention used by `qcs.sampling.to_bitstring_matrix` and the hardware run).
Generator: `scripts/make_controls.py` (project venv python -I, numpy 2.5.3 only; system numpy 1.26 lacks bitwise_count). It transforms every shot in place, keeping
the shot order, the weights/counts and the number of shots unchanged, and writes new .npz files with the same keys.

## Control A: matched random samples (`data/ctrlA_random_N2_1.0975.npz`)
- For every shot and independently for each spin register: expand the 16-bit integer to a 16-element 0/1 vector
  (index i = orbital i), shuffle the vector's positions with `numpy.random.default_rng(20261213).permuted(M, axis=1)`
  (an independent uniform random permutation per row), and pack it back.
- The alpha matrix is permuted first (one call over all 100,000 rows), then the beta matrix (second call, same
  Generator object continuing its stream).
- Effect: every shot keeps exactly its alpha and beta electron counts (Hamming weights), so the per-sample
  electron-count distribution, the valid (5,5) count and the weights are identical to the hardware data; the
  positions of the occupied orbitals become uniformly random given the count.
- `alpha_unique` / `beta_unique` are recomputed from the same transformation (counts are all 1, so unique rows
  and shots coincide row for row before shuffling; the generator applies the same per-row permutation to both).

## Control B: reversed orbital ordering (`data/ctrlB_reversed_N2_1.0975.npz`)
- For every shot: alpha' = bit-reverse of alpha within 16 bits (orbital i -> orbital 15 − i); beta' likewise.
- Alpha and beta are NOT swapped. No randomness.
- Effect: equivalent to reading each 16-character register of the original bitstrings in the opposite order.

## Checks before running (recorded in `data/controls_provenance.json`)
- Same number of shots (100,000); per-shot alpha and beta Hamming weights identical to the hardware data (A, B);
  valid (5,5) count identical (650); weights/counts identical.
- B: reversing twice reproduces the original exactly. A: fraction of shots changed, and mean orbital occupations.

## Runs (unchanged pipeline and settings)
`scripts/run_sqd.py --samples <npz>`: same FCIDUMP Hamiltonian, 100,000 shots, samples_per_batch 1000, 1 batch,
max_dim 2000, 10 iterations, SQD seed 11, 4 threads on cores 0, 2, 4, 6, same safeguards (900 s / 5000 MB per
solve). The only code change to `run_sqd.py` is the new `--samples` option (default = the hardware file, so the
original run's command is unchanged). Outputs: `results/ctrlA_random/`, `results/ctrlB_reversed/`.
The hardware run's outputs in `results/run_main/` are not touched.
