"""Cost of one batch solve: time and peak memory. Moved from sched/cost_model.py (same JSON file, same formulas).

    time    t(d, p) = scale_job * d^alpha * (s + (1 - s) / p)         seconds, MEASURED solver time of one batch
    memory  m(n, p) = (m0 + b * n^g) * (1 + k * (p - 1))               MB above baseline, peak, one batch

d = subspace dimension (= n^2, n = CI strings per spin), p = threads of that batch.
alpha and s are SHARED by all jobs of a problem (s = serial fraction, Amdahl). scale_job differs per job (about 4x
between geometries), so it is learned ONLINE from the job's own measured solves (JobCost.observe); before the first
observation the model's default scale is used. Memory is the same for all jobs.

Fitting (fit_time / fit_memory, used by scripts/fit_models.py): least squares in log time with one free scale per
tuning pool; rows with d < min_dim (10,000) are dropped because fixed overhead dominates them.

Parameters are read from data/cost_model.json. The current file was fitted on LEGACY 12-orbital data
(data/profile.csv). Refit from data/n2_631g_fc/profile_kp.csv when it exists (scripts/fit_models.py).
"""
from __future__ import annotations

import json
import math
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from qcs import DATA
from qcs.types import IterationRecord, JobView

DEFAULT_PATH = DATA / "cost_model.json"
MIN_DIM = 10_000
# Used only if data/cost_model.json is missing: values of the legacy fit, rounded.
FALLBACK = dict(time=dict(alpha=0.73, s=0.24), memory=dict(m0=7.8, b=6.5e-5, g=2.18, k=0.024), min_dim=MIN_DIM)


class JobCost:
    """Per-job time model: shared shape (alpha, s) times a per-job scale learned from the job's own solves."""

    def __init__(self, model: dict, default_log_scale: float):
        self.model = model
        self.obs: list[float] = []  # log residual of the scale, one per observed solve
        self.default = default_log_scale

    def _shape(self, dim: float, cores: int) -> float:
        t = self.model["time"]
        return t["alpha"] * math.log(max(dim, 1.0)) + math.log(t["s"] + (1 - t["s"]) / max(cores, 1))

    def observe(self, dim: float, cores: int, seconds: float) -> None:
        """Feed one MEASURED solver time. Calls with dim < min_dim are ignored (overhead-dominated)."""
        if dim < self.model.get("min_dim", MIN_DIM) or seconds <= 0:
            return
        self.obs.append(math.log(seconds) - self._shape(dim, cores))

    def observe_history(self, history: Sequence[IterationRecord]) -> "JobCost":
        for rec in history:
            for d, s in zip(rec.batch_dims, rec.batch_solve_s):
                self.observe(d, rec.threads_per_batch, s)
        return self

    @property
    def log_scale(self) -> float:
        return sum(self.obs) / len(self.obs) if self.obs else self.default

    def predict_seconds(self, dim: float, cores: int) -> float:
        return math.exp(self.log_scale + self._shape(dim, cores))


class CostModel:
    def __init__(self, model: dict):
        self.model = {**model, "memory": model.get("memory", FALLBACK["memory"])}
        # rough default: scale of the middle geometry; replaced as soon as the job reports a solver call
        self.default_log_scale = model.get("default_log_scale", math.log(0.0012))

    @classmethod
    def load(cls, path: str | Path | None = None) -> "CostModel":
        p = Path(path) if path else DEFAULT_PATH
        return cls(json.loads(p.read_text()) if p.exists() else FALLBACK)

    def new_job(self) -> JobCost:
        return JobCost(self.model, self.default_log_scale)

    def for_job(self, job: JobView) -> JobCost:
        """A JobCost calibrated on every solve in the job's history."""
        return self.new_job().observe_history(job.history)

    def predict_memory_mb(self, unique_strings: float, cores: int) -> float:
        m = self.model["memory"]
        return (m["m0"] + m["b"] * unique_strings ** m["g"]) * (1 + m["k"] * (cores - 1))


# ---- what the next iteration will look like (used by policies) -------------------------------------------------

def predict_strings(job: JobView, max_dim: int | None = None) -> float:
    """CI strings per spin of the next iteration's batches.

    After an iteration: the mean of its batch_strings (strings grow slowly between iterations). Before the first:
    the number of distinct valid alpha/beta strings seen so far (an upper bound for one batch, before recovery).
    """
    if job.history:
        n = float(np.mean(job.history[-1].batch_strings))
    else:
        n = float(max(job.n_unique_alpha, job.n_unique_beta, 1))
    return min(n, max_dim) if max_dim else n


def predict_dim(job: JobView, max_dim: int | None = None) -> float:
    """Subspace dimension of the next iteration's batches (last iteration's mean, or strings^2 before the first)."""
    d = float(np.mean(job.history[-1].batch_dims)) if job.history else predict_strings(job) ** 2
    return min(d, float(max_dim) ** 2) if max_dim else d


# ---- fitting (scripts/fit_models.py) -----------------------------------------------------------------------------

def fit_time(pool: Sequence[str], dim: Sequence[float], cores: Sequence[float], seconds: Sequence[float],
             ) -> tuple[float, float, dict[str, float]]:
    """Fit alpha, s and one log scale per pool by least squares in log time. Returns (alpha, s, {pool: scale})."""
    from scipy.optimize import least_squares

    pools = sorted(set(pool))
    ix = np.array([pools.index(q) for q in pool])
    d, p, y = np.asarray(dim, float), np.asarray(cores, float), np.log(np.asarray(seconds, float))

    def resid(th):
        return th[2:][ix] + th[0] * np.log(d) + np.log(th[1] + (1 - th[1]) / p) - y

    r = least_squares(resid, [0.75, 0.2] + [-7.0] * len(pools),
                      bounds=([0.3, 0.0] + [-30.0] * len(pools), [2.0, 1.0] + [5.0] * len(pools)))
    return float(r.x[0]), float(r.x[1]), {q: float(np.exp(r.x[2 + i])) for i, q in enumerate(pools)}


def fit_memory(strings: Sequence[float], cores: Sequence[float], peak_mb: Sequence[float]) -> dict[str, float]:
    """Fit m(n, p) = (m0 + b n^g)(1 + k (p - 1)) by least squares in MB."""
    from scipy.optimize import least_squares

    n, p, y = np.asarray(strings, float), np.asarray(cores, float), np.asarray(peak_mb, float)

    def resid(th):
        return (th[0] + np.exp(th[1]) * n ** th[2]) * (1 + th[3] * (p - 1)) - y

    r = least_squares(resid, [5, -3, 1.2, 0.01], bounds=([0, -20, 0.5, 0.0], [30, 5, 3, 0.2]))
    return dict(m0=float(r.x[0]), b=float(np.exp(r.x[1])), g=float(r.x[2]), k=float(r.x[3]))
