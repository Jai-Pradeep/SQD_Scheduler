"""Offline oracle and headroom (PROBLEM.md section 4). EVALUATION ONLY: it picks settings using reference energies,
so it lives in qcs/eval and is never a policy.

Input: sweep records (qcs.eval.records) of the `fixed` grid run on the HELD-OUT workload, several seeds per point.
Nothing here is selected for deployment; the oracle is an upper bound on what per-job tuning could gain.

    oracle cost  = sum over jobs j of  min over grid points g of  median over seeds of cost(g, j, seed)
    tuned cost   = sum over jobs j of  median over seeds of cost(tuned fixed's point, j, seed)
    headroom     = (tuned cost - oracle cost) / tuned cost

cost(g, j, seed) = core-seconds + lam * QPU-seconds at which job j first reached its error target in run (g, seed);
+inf if it never did (a median over seeds is then +inf when at least half the seeds missed it). The tuned point is
a grid point, so oracle <= tuned by construction and headroom is in [0, 1] whenever tuned fixed reaches the target.

The CI is a percentile bootstrap over seeds: resample the seed list with replacement, recompute both medians and
the headroom. Same seeds for both, so the comparison is paired.

Limitation (state it with any number from here): per-job settings are picked from SHARED runs in which every job
ran with the same point. A real per-job assignment would change how the jobs interfere on the cluster and the QPU,
so the oracle is an approximation, slightly optimistic. That is acceptable for an upper bound.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from qcs.eval.records import cost_at, finite


def _key(params: dict) -> str:
    return repr(sorted(params.items()))


def cost_cube(records: list[dict], targets: dict[str, float], lam: float = 1.0):
    """(points, jobs, seeds, C) with C[point, job, seed] = cost to reach the job's target (+inf if never).

    Every point must have a record for every seed (a missing record would silently change the medians)."""
    by_point: dict[str, dict[int, dict]] = defaultdict(dict)
    params: dict[str, dict] = {}
    for r in records:
        k = _key(r["params"])
        by_point[k][r["seed"]] = r
        params[k] = r["params"]
    seeds = sorted({s for runs in by_point.values() for s in runs})
    jobs = sorted(targets)
    keys = sorted(by_point)
    for k in keys:
        if sorted(by_point[k]) != seeds:
            raise ValueError(f"grid point {params[k]} lacks seeds {sorted(set(seeds) - set(by_point[k]))}")
    c = np.array([[[finite(cost_at(by_point[k][s]["jobs"][j], targets[j], lam)) for s in seeds] for j in jobs]
                  for k in keys])
    return [params[k] for k in keys], jobs, seeds, c


def _oracle_from(c_med: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per-job minimum over points of the per-point medians, and the argmin."""
    return c_med.min(axis=0), c_med.argmin(axis=0)


def oracle(records: list[dict], targets: dict[str, float], lam: float = 1.0) -> dict:
    """Best grid point per job (lowest median cost to reach that job's target) and the oracle's total cost."""
    pts, jobs, seeds, c = cost_cube(records, targets, lam)
    med = np.median(c, axis=2)
    best, arg = _oracle_from(med)
    per_job = {j: dict(params=pts[arg[i]] if np.isfinite(best[i]) else None,
                       median_cost=float(best[i]) if np.isfinite(best[i]) else None, target_mha=targets[j])
               for i, j in enumerate(jobs)}
    total = float(best.sum()) if np.all(np.isfinite(best)) else None
    return dict(per_job=per_job, total=total, lam=lam, seeds=seeds, n_points=len(pts))


def headroom(records: list[dict], tuned_params: dict, targets: dict[str, float], lam: float = 1.0,
             n_boot: int = 2000, alpha: float = 0.05, seed: int = 0) -> dict:
    """(tuned fixed - oracle) / tuned fixed at equal error, with a bootstrap CI over seeds.

    Returns point estimate, CI, both totals, and the fraction of bootstrap resamples in which tuned fixed missed a
    target (headroom undefined there; those resamples are left out of the CI and the fraction is reported)."""
    pts, jobs, seeds, c = cost_cube(records, targets, lam)
    keys = [_key(p) for p in pts]
    if _key(tuned_params) not in keys:
        raise ValueError("tuned fixed's parameters are not a point of this grid")
    t = keys.index(_key(tuned_params))

    def stats(cs: np.ndarray):
        med = np.median(cs, axis=-1)  # (..., points, jobs)
        orc = med.min(axis=-2).sum(axis=-1)
        tun = med[..., t, :].sum(axis=-1)
        return orc, tun

    orc, tun = stats(c)
    point = None if not np.isfinite(tun) else float((tun - orc) / tun)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(seeds), size=(n_boot, len(seeds)))
    parts = [stats(np.moveaxis(c[:, :, idx[i:i + 100]], 2, 0))  # (chunk, points, jobs, seeds)
             for i in range(0, n_boot, 100)]
    b_orc = np.concatenate([p[0] for p in parts])
    b_tun = np.concatenate([p[1] for p in parts])
    ok = np.isfinite(b_tun)
    h = (b_tun[ok] - b_orc[ok]) / b_tun[ok]
    ci = (float(np.quantile(h, alpha / 2)), float(np.quantile(h, 1 - alpha / 2))) if h.size else (None, None)
    return dict(headroom=point, ci=ci, oracle_total=float(orc) if np.isfinite(orc) else None,
                tuned_total=float(tun) if np.isfinite(tun) else None, undefined_frac=float(1 - ok.mean()),
                lam=lam, targets=targets, seeds=seeds, n_points=len(pts))
