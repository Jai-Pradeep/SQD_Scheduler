"""Value of more batches: what does diagonalizing K' independent subspaces instead of K buy?

An iteration keeps the lowest of its K batch energies. Treat the batch energies as independent Gaussian draws
N(mu, sigma^2). Then

    E[min of K] = mu - sigma * c(K),    c(K) = expected maximum of K standard normal variables
    c(1) = 0, c(2) = 0.564, c(3) = 0.846, c(4) = 1.029, c(8) = 1.424 (computed exactly here by integration)

so going from K to K' batches is expected to lower the iteration's energy by sigma * (c(K') - c(K)).
sigma needs K >= 2 in at least one iteration. A K = 2 iteration gives an estimate with a single degree of freedom,
so recent_sigma() pools the last few iterations.

Assumption to keep in mind: batches of one iteration share carried-over strings, so they are positively correlated
and the true benefit of more batches is probably smaller than this independent-Gaussian estimate.
"""
from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache

import numpy as np
from scipy.special import ndtr

from qcs.types import IterationRecord


@lru_cache(maxsize=None)
def c_k(k: int) -> float:
    """Expected maximum of k i.i.d. standard normals: integral of x * k * phi(x) * Phi(x)^(k-1) dx."""
    if k < 1:
        raise ValueError("k must be >= 1")
    if k == 1:
        return 0.0
    x = np.linspace(-12.0, 12.0, 24_001)
    phi = np.exp(-0.5 * x * x) / np.sqrt(2 * np.pi)
    return float(np.trapezoid(x * k * phi * ndtr(x) ** (k - 1), x))


def mean_std(energies: Sequence[float]) -> tuple[float, float | None]:
    """Sample mean and standard deviation (ddof=1) of one iteration's batch energies; std is None if K < 2."""
    e = np.asarray(energies, float)
    return float(e.mean()), (float(e.std(ddof=1)) if len(e) >= 2 else None)


def expected_min(mu: float, sigma: float, k: int) -> float:
    """E[min of k Gaussian batch energies]."""
    return mu - sigma * c_k(k)


def gain_more_batches(sigma: float, k_from: int, k_to: int) -> float:
    """Expected extra lowering of the iteration energy from k_from to k_to batches (same units as sigma)."""
    return sigma * (c_k(k_to) - c_k(k_from))


def recent_sigma(history: Sequence[IterationRecord], window: int = 3) -> float | None:
    """Pooled batch-energy standard deviation (Hartree) over the last `window` iterations that had K >= 2.

    Pooled variance = sum over iterations of (K_i - 1) s_i^2 / sum of (K_i - 1). Returns None if no iteration
    had two or more batches.
    """
    num = den = 0.0
    used = 0
    for rec in reversed(history):
        if used >= window:
            break
        if len(rec.batch_energies) >= 2:
            _, s = mean_std(rec.batch_energies)
            num += (len(rec.batch_energies) - 1) * s * s
            den += len(rec.batch_energies) - 1
            used += 1
    return float(np.sqrt(num / den)) if den else None
