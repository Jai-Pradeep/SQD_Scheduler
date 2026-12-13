"""Convergence and stopping: predict how much lower a job's energy can still go.

Gains are computed from the job's best energy after each iteration (never increasing), in mHa:

    g_t = (E_{t-1} - E_t) * 1000,  t >= 1

Gain ratio       r = median of g_t / g_{t-1} over the last `window` (3) pairs, clipped to [0, r_max = 0.95].
                     If g_{t-1} = 0 and g_t = 0 the ratio is 0 (no progress); if g_{t-1} = 0 and g_t > 0 the
                     pair is skipped (undefined).
Remaining gain   g_t * r / (1 - r)          sum of a geometric series with ratio r starting after g_t
Next gain        g_t * r                    used by the allocator as the predicted value of one more iteration

Stopping rule (StopRule.check), any of:
  1. predicted remaining gain < eps for `patience` (2) iterations in a row;
  2. missing mass < tau (new shots rarely bring new strings) and the last `patience` gains are all < eps;
  3. the policy's own budget (iterations, shots) is exhausted -- handled by the policy, not here.
eps defaults to 0.5 mHa, a third of chemical accuracy (1.6 mHa): a job that can gain less than that is done.
Rule 1 needs at least 3 iterations (2 gains make 1 ratio), so with patience 2 it can fire from iteration 4 on.

Deviation from docs/PROBLEM.md section 5, which states rule 2 with the last gain only: on synthetic curves with
batch noise comparable to late gains, a single small gain stopped jobs with 1-2 mHa still to gain (while rule 1's
own forecast was > eps). Rule 2 therefore uses the same patience as rule 1.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

_TINY = 1e-9  # mHa: gains below this count as zero


def gains_mha(best_energies: Sequence[float]) -> list[float]:
    """g_t = (E_{t-1} - E_t) in mHa for t = 1 .. T-1."""
    e = list(best_energies)
    return [(e[i - 1] - e[i]) * 1e3 for i in range(1, len(e))]


def gain_ratio(gains: Sequence[float], window: int = 3, r_max: float = 0.95) -> float | None:
    """Median of the last `window` ratios g_t / g_{t-1}, clipped to [0, r_max]; None if no ratio is defined."""
    ratios = []
    for prev, cur in zip(gains[:-1], gains[1:]):
        if prev > _TINY:
            ratios.append(cur / prev)
        elif cur <= _TINY:
            ratios.append(0.0)
    if not ratios:
        return None
    return float(np.clip(np.median(ratios[-window:]), 0.0, r_max))


def remaining_gain(gains: Sequence[float], window: int = 3, r_max: float = 0.95) -> float | None:
    """Predicted total further gain g_t * r / (1 - r) in mHa; None until a ratio can be computed."""
    r = gain_ratio(gains, window, r_max)
    if r is None:
        return None
    return max(0.0, gains[-1]) * r / (1.0 - r)


def next_gain(gains: Sequence[float], r_prior: float, window: int = 3, r_max: float = 0.95) -> float | None:
    """Predicted gain of the next iteration, g_t * r (r_prior when no ratio is known yet); None if no gain yet."""
    if not gains:
        return None
    r = gain_ratio(gains, window, r_max)
    return max(0.0, gains[-1]) * (r_prior if r is None else r)


@dataclass(frozen=True)
class StopRule:
    """The stopping rule. Thresholds:

    eps_mha      0.5   gain (mHa) considered negligible; a third of chemical accuracy.
    patience     2     consecutive iterations the remaining-gain prediction must stay below eps (one noisy
                       iteration must not stop a job).
    tau          0.002 missing mass (new-string probability per shot) considered "sampling is exhausted".
                       From the tuning pools: about 0.007 at 5-10k shots, 0.001-0.003 at 40k shots.
    window, r_max      see gain_ratio.
    """

    eps_mha: float = 0.5
    patience: int = 2
    tau: float = 0.002
    window: int = 3
    r_max: float = 0.95

    def check(self, best_energies: Sequence[float], missing_mass: float) -> str | None:
        """Return the reason to stop ('converged' or 'saturated'), or None to continue."""
        g = gains_mha(best_energies)
        if not g:
            return None
        ok = 0
        for end in range(len(g), max(0, len(g) - self.patience), -1):
            rem = remaining_gain(g[:end], self.window, self.r_max)
            if rem is None or rem >= self.eps_mha:
                break
            ok += 1
        if ok >= self.patience:
            return "converged"
        recent = g[-self.patience:]
        if missing_mass < self.tau and len(recent) == self.patience and all(abs(x) < self.eps_mha for x in recent):
            return "saturated"
        return None
