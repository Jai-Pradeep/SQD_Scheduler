"""Where replayed energies come from. A curve maps (subspace dimension d, iteration) to a batch energy.

RecordedCurve (preferred): built from live telemetry of the same problem and pool (`iteration` lines).
    Every recorded batch gives a point (d, E). E(d) is the non-increasing least-squares fit of those points in
    log d (pool-adjacent-violators), interpolated linearly in log d and held flat outside the recorded range. Batch
    noise sigma = median of the recorded per-iteration batch standard deviations (K >= 2).
    COVERAGE. Outside [d_min, d_max] the flat hold is not an estimate, and it is biased in a known direction:
      below d_min  a smaller subspace gets the energy of the smallest RECORDED one: OPTIMISTIC (too low an error);
      above d_max  a larger subspace gets no credit beyond the largest recorded one: PESSIMISTIC.
    `coverage(d)` says which case applies. qcs.sim.replay refuses such batches by default (EnergyCoverageError);
    with ReplayConfig.uncovered = "flag" it runs and records them instead. Neither mode invents a value.
    Also recovered from the same telemetry, as the replay's ground truth for classical costs (all MODELED in
    replay): the job's solve-time scale (fitted on every batch, no min_dim cut), per-batch overhead
    (allocated time - solve time, worker/IPC cost), and prep time.

SyntheticCurve (until 16-orbital telemetry exists): made-up shape, for testing mechanics ONLY.
    error_mHa(d, t) = a_mha * (d / 1e4)^(-beta) * (1 + c * gamma^t),  E = e_limit + error / 1000
    e_limit is a synthetic number chosen here, not a reference energy. Conclusions about which policy is better
    must not be drawn from synthetic replays.

Assumption shared with the goodput policy (so replay cannot test it): batch energies are curve + independent
Gaussian noise, so more batches help exactly as the Gaussian model says. Live runs must check that.
"""
from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class SyntheticCurve:
    e_limit: float = -109.0
    a_mha: float = 20.0
    beta: float = 1.0
    c: float = 1.0
    gamma: float = 0.5
    sigma_frac: float = 0.1  # batch noise = sigma_frac * error at that d

    def mean(self, d: float, it: int) -> float:
        return self.e_limit + self.error_mha(d, it) * 1e-3

    def error_mha(self, d: float, it: int) -> float:
        return self.a_mha * (max(d, 1.0) / 1e4) ** (-self.beta) * (1 + self.c * self.gamma ** it)

    def sigma(self, d: float, it: int) -> float:
        return self.sigma_frac * self.error_mha(d, it) * 1e-3

    def floor(self) -> float:
        return self.e_limit  # variational: no batch goes below the limit

    def batch_energies(self, dims, it, rng) -> list[float]:
        return [max(self.floor(), self.mean(d, it) + rng.normal(0, self.sigma(d, it))) for d in dims]


def _isotonic_decreasing(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Least-squares non-increasing fit of y (x sorted ascending), pool-adjacent-violators."""
    blocks = []  # [sum, count]
    for v in y:
        blocks.append([v, 1])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] < blocks[-1][0] / blocks[-1][1]:
            s, c = blocks.pop()
            blocks[-1][0] += s
            blocks[-1][1] += c
    return np.concatenate([[s / c] * c for s, c in blocks])


class EnergyCoverageError(ValueError):
    """A replayed batch's subspace dimension lies outside the recorded telemetry's range for its pool."""


@dataclass
class RecordedCurve:
    log_d: np.ndarray
    energy: np.ndarray
    sigma_h: float
    log_scale: float | None = None  # solve-time scale of this pool (cost-model shape), from recorded batches
    overhead_s: float | None = None
    prep_s: float | None = None

    @property
    def d_min(self) -> float:
        return float(np.exp(self.log_d[0]))

    @property
    def d_max(self) -> float:
        return float(np.exp(self.log_d[-1]))

    def coverage(self, d: float) -> str:
        """'below', 'in' or 'above' the recorded range of d (endpoints are inside)."""
        ld = np.log(max(d, 1.0))
        if ld < self.log_d[0] - 1e-12:
            return "below"
        if ld > self.log_d[-1] + 1e-12:
            return "above"
        return "in"

    def mean(self, d: float, it: int) -> float:
        return float(np.interp(np.log(max(d, 1.0)), self.log_d, self.energy))

    def sigma(self, d: float, it: int) -> float:
        return self.sigma_h

    def floor(self) -> float:
        return -np.inf

    def batch_energies(self, dims, it, rng) -> list[float]:
        return [self.mean(d, it) + rng.normal(0, self.sigma_h) for d in dims]


def load_iterations(paths: Iterable[str | Path]) -> list[dict]:
    """All `iteration` lines of telemetry.jsonl files (or run dirs), each tagged with its problem and pool."""
    out = []
    for p in paths:
        p = Path(p)
        f = p / "telemetry.jsonl" if p.is_dir() else p
        pools = {}
        for line in f.read_text().splitlines():
            x = json.loads(line)
            if x["type"] == "run":
                pools = {j["job_id"]: (j["problem"], j["pool"]) for j in x["jobs"]}
            elif x["type"] == "iteration":
                x["problem"], x["pool"] = pools.get(x["job_id"], (None, None))
                out.append(x)
    return out


def recorded_curves(paths: Iterable[str | Path], time_model: dict | None = None,
                    ) -> dict[tuple[str, str], RecordedCurve]:
    """One RecordedCurve per (problem, pool) found in the telemetry. time_model = cost model's {'alpha', 's'}."""
    by_pool = defaultdict(list)
    for it in load_iterations(paths):
        by_pool[(it["problem"], it["pool"])].append(it)
    curves = {}
    for key, its in by_pool.items():
        d = np.array([x for it in its for x in it["batch_dims"]], float)
        e = np.array([x for it in its for x in it["batch_energies"]], float)
        order = np.argsort(d, kind="stable")
        ld = np.log(d[order])
        fit = _isotonic_decreasing(ld, e[order])
        ux, idx = np.unique(ld, return_index=True)  # np.interp needs distinct x; fit is constant on ties
        stds = [np.std(it["batch_energies"], ddof=1) for it in its if len(it["batch_energies"]) >= 2]
        curve = RecordedCurve(ux, fit[idx], float(np.median(stds)) if stds else 0.0)
        if time_model:
            a, s = time_model["alpha"], time_model["s"]
            res = [np.log(t) - a * np.log(dd) - np.log(s + (1 - s) / it["threads_per_batch"])
                   for it in its for dd, t in zip(it["batch_dims"], it["batch_solve_s"]) if t > 0]
            curve.log_scale = float(np.mean(res)) if res else None
        # allocated time per batch minus its solve time = worker/IPC overhead (first iteration includes warm-up)
        ov = [it["core_seconds"] / (it["threads_per_batch"] * it["num_batches"]) - np.mean(it["batch_solve_s"])
              for it in ([it for it in its if it["iteration"] > 0] or its)]
        curve.overhead_s = float(max(0.0, np.median(ov)))
        curve.prep_s = float(np.median([it["prep_s"] for it in its]))
        curves[key] = curve
    return curves
