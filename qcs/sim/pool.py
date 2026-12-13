"""Shot pools for replay, loaded with numpy only (no qiskit/pyscf import, so replay starts in well under a second).

A job that has received n shots sees the first n shots of its pool, exactly as in the live runtime.

string_stats  same numbers as qcs.sqd_step.SQDJob.string_stats (checked by a test): frequency-of-frequency of
              the valid-weight alpha and beta strings among the received shots, and their distinct counts.

SubspaceProxy stands in for configuration recovery + subsampling + carry-over, which need the real SQD code:
  1. keep the received shots whose alpha AND beta strings have the right Hamming weight (live recovery would also
     repair the others: at p_flip = 0.01 only 79% (12 orbitals) and 73% (16 orbitals) of shots are valid, so the
     proxy sees fewer distinct configurations than the live code, and may under-estimate subspace size);
  2. a batch draws `samples_per_batch` DISTINCT configurations without replacement, weighted by their counts
     (all of them if there are fewer), like qiskit_addon_sqd's subsample;
  3. its CI strings are the union of the drawn alpha and beta strings (symmetrize_spin=True, as the runtime
     default) plus the strings carried over from the previous iteration's chosen batch;
  4. carry-over keeps the `carry_frac` (default 1 = all) most frequent strings of the chosen batch (the live code
     keeps strings whose occupancy is above a threshold, which we cannot compute without the solve). On the
     n2_sto6g fixture, carry_frac = 1 reproduces the recorded strings per iteration within 1-2 strings;
     smaller values add nothing (the frequent strings are drawn again anyway);
  5. strings are capped at max_dim, and dim = strings^2.
The proxy's strings should be compared with recorded batch_strings once 16-orbital telemetry exists.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from qcs import DATA
from qcs.types import FREQ_K_MAX


@dataclass
class SimPool:
    problem: str
    name: str
    norb: int
    nelec: tuple[int, int]
    alpha: np.ndarray
    beta: np.ndarray

    @classmethod
    def load(cls, problem: str, name: str, root: Path = DATA) -> "SimPool":
        z = np.load(root / problem / "pools" / f"{name}.npz")
        return cls(problem, name, int(z["norb"]), tuple(int(x) for x in z["nelec"]),
                   z["alpha"].astype(np.int64), z["beta"].astype(np.int64))

    def __len__(self) -> int:
        return len(self.alpha)


def freq_of_freq(values: np.ndarray, k_max: int = FREQ_K_MAX) -> tuple[int, ...]:
    """(n_1, ..., n_kmax): number of distinct values seen exactly k times."""
    if len(values) == 0:
        return (0,) * k_max
    _, counts = np.unique(values, return_counts=True)
    return tuple(int(x) for x in np.bincount(counts, minlength=k_max + 1)[1:k_max + 1])


def string_stats(pool: SimPool, n: int):
    """(freq_alpha, freq_beta, n_unique_alpha, n_unique_beta) over the first n shots, valid weights only."""
    a, b = pool.alpha[:n], pool.beta[:n]
    va = a[np.bitwise_count(a) == pool.nelec[0]]
    vb = b[np.bitwise_count(b) == pool.nelec[1]]
    return freq_of_freq(va), freq_of_freq(vb), len(np.unique(va)), len(np.unique(vb))


def raw_stats(pool: SimPool, n: int) -> tuple[int, float]:
    """(distinct raw (alpha, beta) bitstrings, fraction of shots with both weights right) over the first n shots."""
    a, b = pool.alpha[:n], pool.beta[:n]
    key = a << pool.norb | b
    valid = (np.bitwise_count(a) == pool.nelec[0]) & (np.bitwise_count(b) == pool.nelec[1])
    return len(np.unique(key)), float(valid.mean()) if n else 0.0


@dataclass
class SubspaceProxy:
    pool: SimPool
    carry_frac: float = 1.0  # calibrated on the n2_sto6g fixture: 1.0 reproduces recorded growth, < 1 adds nothing
    carry: np.ndarray = field(default_factory=lambda: np.zeros(0, np.int64))
    _cache: tuple | None = None

    def _configs(self, n: int):
        if self._cache is None or self._cache[0] != n:
            a, b = self.pool.alpha[:n], self.pool.beta[:n]
            ok = (np.bitwise_count(a) == self.pool.nelec[0]) & (np.bitwise_count(b) == self.pool.nelec[1])
            pairs, counts = np.unique(np.stack([a[ok], b[ok]], axis=1), axis=0, return_counts=True)
            self._cache = (n, pairs, counts)
        return self._cache[1], self._cache[2]

    def batch(self, n_shots: int, samples_per_batch: int, max_dim: int | None, rng: np.random.Generator):
        """Return (strings array, string counts in the drawn configurations) of one batch."""
        pairs, counts = self._configs(n_shots)
        if len(pairs) > samples_per_batch:
            idx = rng.choice(len(pairs), size=samples_per_batch, replace=False, p=counts / counts.sum())
            pairs, counts = pairs[idx], counts[idx]
        strings = np.concatenate([pairs[:, 0], pairs[:, 1], self.carry])
        weights = np.concatenate([counts, counts, np.zeros(len(self.carry), counts.dtype)])
        uniq, inv = np.unique(strings, return_inverse=True)
        w = np.bincount(inv, weights=weights, minlength=len(uniq))
        if max_dim is not None and len(uniq) > max_dim:
            keep = np.argsort(-w, kind="stable")[:max_dim]
            uniq, w = uniq[keep], w[keep]
        return uniq, w

    def choose(self, strings: np.ndarray, weights: np.ndarray) -> None:
        """Carry the most frequent carry_frac of the chosen batch's strings into the next iteration."""
        k = int(round(self.carry_frac * len(strings)))
        self.carry = strings[np.argsort(-weights, kind="stable")[:k]] if k else np.zeros(0, np.int64)
