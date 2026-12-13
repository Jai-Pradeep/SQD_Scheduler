"""Value of more shots: how many NEW CI strings would m more shots bring?

Input is the frequency-of-frequency vector (n_1, ..., n_10) of a job's strings (JobView.string_freq_alpha/beta):
n_k = number of distinct strings seen exactly k times among the job's shots.

Good-Turing missing mass        M = n_1 / n
    Estimated probability that the next shot shows a string never seen before.
Good-Toulmin                    U(m) = -sum_k (-t)^k n_k,   t = m / n
    Expected number of new distinct strings among m more shots. Unbiased and reliable for t <= 1, so requests are
    capped at doubling the current shots (t_max = 1). Only n_1..n_10 are known; the omitted terms are multiplied
    by t^k with k > 10, which is negligible for t <= 0.5 and small for t = 1 (checked on the tuning pools: the
    truncated sum is within about a factor of 2 of the realised count, the same scatter as the binomially smoothed
    estimator of Orlitsky et al. 2016, so the plain estimator is used).

What is n?  The runtime counts only strings with the right Hamming weight, but over ALL received shots. We use
n = shots received. Then n_1 / n is the probability that the next SHOT is valid AND new, i.e. the yield per shot
that a request actually buys. U(m) depends only on t = m / n, and if a constant fraction f of shots is valid both
n and m scale by f, so t (and U) are unchanged.

Caveat (measured on the pools, see docs/batch1_review.md): with modeled bit-flip noise, n_1 stays around 30-100
even at 40k shots, so the missing mass decays slowly (about 0.007 at 5-10k shots, 0.001-0.003 at 40k).
Many singletons are noise strings; whether they help the energy is not modeled here.
"""
from __future__ import annotations

from collections.abc import Sequence

from qcs.types import JobView


def missing_mass(freq: Sequence[int], n: int) -> float:
    """Good-Turing estimate n_1 / n of the chance that the next shot shows a new string (1.0 if n == 0)."""
    if n <= 0:
        return 1.0
    return min(1.0, freq[0] / n) if freq else 0.0


def good_toulmin(freq: Sequence[int], n: int, m: int, t_max: float = 1.0) -> float:
    """Expected number of new distinct strings among m more shots, given n shots so far.

    t = m / n is clipped to t_max (default 1: the estimator's variance blows up beyond doubling the sample).
    The result is clipped at 0 (an alternating sum can go slightly negative when n_2 > n_1).
    """
    if m <= 0 or not freq:
        return 0.0
    if n <= 0:
        return float(m)  # nothing seen yet: every shot may be new
    t = min(m / n, t_max)
    u = -sum((-t) ** k * nk for k, nk in enumerate(freq, start=1))
    return max(0.0, float(u))


def job_missing_mass(job: JobView) -> float:
    """Per-shot discovery probability of the job: the larger of the alpha and beta missing masses."""
    n = job.shots_available
    return max(missing_mass(job.string_freq_alpha, n), missing_mass(job.string_freq_beta, n))


def job_new_strings(job: JobView, m: int, t_max: float = 1.0) -> float:
    """Expected new alpha strings plus new beta strings from m more shots (Good-Toulmin on each spin)."""
    n = job.shots_available
    return (good_toulmin(job.string_freq_alpha, n, m, t_max) +
            good_toulmin(job.string_freq_beta, n, m, t_max))
