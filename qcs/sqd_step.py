"""One SQD job, advanced one configuration-recovery iteration at a time.

qiskit-addon-sqd's diagonalize_fermionic_hamiltonian runs the whole loop with samples and batch settings fixed at
call time. A scheduler needs to add shots and change (samples_per_batch, num_batches, max_dim, threads) between
iterations, so this module re-creates the loop body from the package's PUBLIC pieces, in the same order and with
the same random-number consumption (verified by tests/test_sqd_step.py against the official function):

    recover_configurations (or postselect on the first iteration without occupancies)
    -> subsample -> batch_to_ci_strings (+ carryover) -> max_dim truncation + sort
    -> solve each batch (in qcs.worker, possibly in parallel) -> keep the lowest energy
    -> its occupancies seed recovery, its carryover strings seed the next subspaces.

Equivalent to the official loop with StandardPolicy. Differences: no internal convergence test (the policy decides
when to stop) and batches are solved as separate tasks so they can run in parallel.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
from qiskit_addon_sqd.configuration_recovery import recover_configurations
from qiskit_addon_sqd.fermion import batch_to_ci_strings
from qiskit_addon_sqd.subsampling import postselect_by_hamming_right_and_left, subsample

from qcs.sampling import Pool, to_bitstring_matrix
from qcs.types import FREQ_K_MAX


def unique_ordered(vals: np.ndarray) -> np.ndarray:
    _, idx = np.unique(vals, return_index=True)
    idx.sort()
    return vals[idx]


def apply_shape_constraints(strs_a, strs_b, max_dim: int | None, symmetrize_spin: bool):
    """Same as qiskit_addon_sqd.fermion._apply_shape_constraints with no include_configurations."""
    if symmetrize_spin:
        strs_a = strs_b = unique_ordered(np.asarray(strs_a))[:max_dim]
    else:
        strs_a = unique_ordered(np.asarray(strs_a))[:max_dim]
        strs_b = unique_ordered(np.asarray(strs_b))[:max_dim]
    # Sorted order is required: PySCF's selected_ci locates excitations by binary search.
    return np.sort(strs_a), np.sort(strs_b)


def freq_of_freq(values: np.ndarray, k_max: int = FREQ_K_MAX) -> tuple[int, ...]:
    """(n_1, ..., n_kmax): number of distinct values seen exactly k times."""
    if len(values) == 0:
        return (0,) * k_max
    _, counts = np.unique(values, return_counts=True)
    bc = np.bincount(counts, minlength=k_max + 1)
    return tuple(int(x) for x in bc[1 : k_max + 1])


@dataclass
class Prepared:
    iteration: int
    subspaces: list[tuple[np.ndarray, np.ndarray]]
    samples_per_batch: int
    num_batches: int
    max_dim: int | None
    shots_used: int
    n_unique_bitstrings: int
    valid_fraction: float
    prep_s: float


@dataclass
class BatchResult:
    energy: float  # electronic energy (no ecore)
    occupancies: tuple[np.ndarray, np.ndarray]
    carryover: tuple[np.ndarray, np.ndarray]


class SQDJob:
    def __init__(self, job_id: str, pool: Pool, *, seed: int = 0, symmetrize_spin: bool = True,
                 use_hf_occupancies: bool = True):
        self.job_id = job_id
        self.pool = pool
        self.norb, self.nelec = pool.norb, pool.nelec
        self.symmetrize_spin = symmetrize_spin
        self.rng = np.random.default_rng(seed)
        self.n_shots = 0
        self.iteration = 0
        self.occupancies = pool.hf_occupancies() if use_hf_occupancies else None
        self.carry_a = np.array([], dtype=np.int64)
        self.carry_b = np.array([], dtype=np.int64)
        self.best_energy: float | None = None  # total energy
        self._raw_cache: tuple[int, np.ndarray, np.ndarray] | None = None

    # ---- shots -------------------------------------------------------------------------
    @property
    def shots_remaining(self) -> int:
        return self.pool.size - self.n_shots

    def add_shots(self, n: int) -> int:
        n = max(0, min(n, self.shots_remaining))
        self.n_shots += n
        return n

    def _valid_mask(self, a, b):
        return (np.bitwise_count(a) == self.nelec[0]) & (np.bitwise_count(b) == self.nelec[1])

    def string_stats(self):
        """Frequency-of-frequency counts of alpha and beta strings (correct Hamming weight only) over received shots."""
        a, b = self.pool.alpha[: self.n_shots], self.pool.beta[: self.n_shots]
        va = a[np.bitwise_count(a) == self.nelec[0]]
        vb = b[np.bitwise_count(b) == self.nelec[1]]
        return freq_of_freq(va), freq_of_freq(vb), len(np.unique(va)), len(np.unique(vb))

    def raw(self):
        """Unique bitstrings and probabilities of all received shots (same as the official function's input step)."""
        if self._raw_cache is None or self._raw_cache[0] != self.n_shots:
            bm = to_bitstring_matrix(self.pool.alpha[: self.n_shots], self.pool.beta[: self.n_shots], self.norb)
            raw, counts = np.unique(bm, axis=0, return_counts=True)
            self._raw_cache = (self.n_shots, raw, counts / len(bm))
        return self._raw_cache[1], self._raw_cache[2]

    # ---- one iteration ---------------------------------------------------------------------
    def prepare(self, samples_per_batch: int, num_batches: int, max_dim: int | None = None) -> Prepared:
        if self.n_shots == 0:
            raise ValueError(f"{self.job_id}: cannot run an SQD iteration with no shots")
        t0 = time.perf_counter()
        raw, probs = self.raw()
        na, nb = self.nelec
        if self.occupancies is None:
            bitstrings, p = postselect_by_hamming_right_and_left(raw, probs.copy(), hamming_right=na, hamming_left=nb)
            if not bitstrings.size:
                raise ValueError(f"{self.job_id}: no valid bitstrings and no occupancies to recover from")
        else:
            bitstrings, p = recover_configurations(raw, probs, self.occupancies, na, nb, rand_seed=self.rng)
        batches = subsample(bitstrings, p, samples_per_batch=samples_per_batch, num_batches=num_batches,
                            rand_seed=self.rng)
        subspaces = []
        for batch in batches:
            sa, sb = batch_to_ci_strings(batch, self.norb, self.carry_a, self.carry_b,
                                         symmetrize_spin=self.symmetrize_spin)
            subspaces.append(apply_shape_constraints(sa, sb, max_dim, self.symmetrize_spin))
        a, b = self.pool.alpha[: self.n_shots], self.pool.beta[: self.n_shots]
        return Prepared(
            iteration=self.iteration, subspaces=subspaces, samples_per_batch=samples_per_batch,
            num_batches=num_batches, max_dim=max_dim, shots_used=self.n_shots, n_unique_bitstrings=len(raw),
            valid_fraction=float(self._valid_mask(a, b).mean()), prep_s=time.perf_counter() - t0,
        )

    def finish(self, results: list[BatchResult]) -> tuple[int, float]:
        """Absorb the batch results of the prepared iteration. Returns (index of chosen batch, its total energy)."""
        i = int(np.argmin([r.energy for r in results]))  # StandardPolicy.select_result: min energy, first on ties
        chosen = results[i]
        e_total = chosen.energy + self.pool.ecore
        if self.best_energy is None or e_total < self.best_energy:
            self.best_energy = e_total
        self.occupancies = chosen.occupancies
        self.carry_a, self.carry_b = chosen.carryover
        self.iteration += 1
        return i, e_total
