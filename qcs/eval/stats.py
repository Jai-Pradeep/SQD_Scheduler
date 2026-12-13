"""Summary statistics over seeds: percentile bootstrap confidence intervals, plain and paired.

Every comparison in batch 3 is "median over seeds, with a 95% bootstrap CI". Seeds are few (5-10), so the CI is
wide, and that is the honest answer: do not replace it with a normal approximation.

    bootstrap_ci([3.1, 2.9, 3.4, 3.0, 3.3])          -> (3.1, 2.9, 3.4)     (point, lo, hi)
    paired_ratio_ci(goodput_costs, fixed_costs)       -> median of per-seed ratios a_i / b_i, with its CI

Paired: a[i] and b[i] must come from the same seed (same pools and arrivals). The ratio per seed removes the
seed-to-seed variation both policies share; what is left is the policies' difference plus their own noise.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np

Stat = Callable[[np.ndarray], float]


def _median(x: np.ndarray) -> float:
    return float(np.median(x))


def bootstrap_ci(values: Sequence[float], stat: Stat = _median, n: int = 10_000, alpha: float = 0.05,
                 seed: int = 0) -> tuple[float, float, float]:
    """(stat(values), lower, upper): percentile bootstrap over resamples of `values` with replacement.

    +inf is allowed and means "target not reached" (worse than any finite cost): the median is +inf when at least
    half the values are, and so is a CI bound. NaN and None are not allowed: decide first what they mean.
    Quantiles use the inverted CDF (no interpolation), so an infinite neighbour never turns a bound into NaN."""
    x = np.asarray(values, float)
    if x.size == 0:
        raise ValueError("bootstrap_ci needs at least one value")
    if np.any(np.isnan(x)) or np.any(x == -np.inf):
        raise ValueError("bootstrap_ci got NaN or -inf; handle missing results before calling it")
    point = stat(x)
    if x.size == 1:
        return point, point, point
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, x.size, size=(n, x.size))
    if stat is _median:
        boots = np.median(x[idx], axis=1)
    else:
        boots = np.array([stat(x[i]) for i in idx])
    lo, hi = np.quantile(boots, [alpha / 2, 1 - alpha / 2], method="inverted_cdf")
    return point, float(lo), float(hi)


def paired_ratio_ci(a: Sequence[float], b: Sequence[float], stat: Stat = _median, n: int = 10_000,
                    alpha: float = 0.05, seed: int = 0) -> tuple[float, float, float]:
    """Median (or `stat`) of the per-seed ratios a[i] / b[i], with a percentile bootstrap CI over seeds.

    < 1 means a is cheaper than b. Pairs where b[i] == 0, or both are +inf, are rejected (the ratio is undefined);
    drop them first and say how many were dropped."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != b.shape:
        raise ValueError("paired values must have the same length (one pair per seed)")
    if np.any(b == 0) or np.any(np.isinf(a) & np.isinf(b)):
        raise ValueError("paired_ratio_ci: a pair has b == 0 or both infinite, the ratio is undefined")
    return bootstrap_ci(a / b, stat=stat, n=n, alpha=alpha, seed=seed)


def fmt_ci(ci: tuple[float, float, float] | None, fmt: str = ".1f") -> str:
    """'3.1 [2.9, 3.4]', or '-' for None."""
    if ci is None:
        return "-"
    p, lo, hi = ci
    return f"{p:{fmt}} [{lo:{fmt}}, {hi:{fmt}}]"
