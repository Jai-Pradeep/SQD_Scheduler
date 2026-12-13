"""Compact per-run records for sweeps: one JSON line per (policy, grid point, seed). Evaluation side (errors).

A full sweep runs thousands of replays, too many to keep as run directories. A record keeps what the selection
rule, the equal-error comparison and the oracle need:

    {"label", "policy", "params", "point", "seed", "phase",
     "totals": run_point() without "run",
     "jobs": {job_id: {"final_error_mha", "core_s", "qpu_s", "shots", "jct_s", "iterations", "stop_reason",
                       "ref_kind", "curve": [[iteration, t, core_s, qpu_s, shots, best_energy, error_mha], ...]}}}

Errors are best energy minus the reference (FCI for recorded replays and live runs; the synthetic limit for a
synthetic replay, flagged by ref_kind == "synthetic"). Only qcs.eval computes them.
Classical costs in a replay record are MODELED; QPU costs are always MODELED.
"""
from __future__ import annotations

import math

from qcs.eval.curves import Point, cost_to_reach, job_curves_from, run_point_from
from qcs.eval.metrics import evaluate_summary


def make_record(summary: dict, lines: list[dict], **meta) -> dict:
    """Record of one run from its summary and telemetry lines (in memory); `meta` (label, params, seed...) is
    copied in as is."""
    ev = evaluate_summary(summary)
    curves = job_curves_from(summary, lines)
    totals = {k: v for k, v in run_point_from(summary).items() if k != "run"}
    jobs = {}
    for r in ev["jobs"]:
        jid = r["job_id"]
        jobs[jid] = dict(
            final_error_mha=r["error_mha"], core_s=r["core_seconds"], qpu_s=r["qpu_service_s"], shots=r["shots"],
            jct_s=r["jct_s"], iterations=r["iterations"], stop_reason=r["stop_reason"], ref_kind=r["ref_kind"],
            curve=[[p.iteration, p.t, p.core_s, p.qpu_s, p.shots, p.best_energy, p.error_mha]
                   for p in curves.get(jid, [])])
    return dict(**meta, totals=totals, jobs=jobs)


def points(job_rec: dict) -> list[Point]:
    return [Point(*row) for row in job_rec["curve"]]


def cost_at(job_rec: dict, target_mha: float, lam: float = 0.0, kind: str = "core_s") -> float | None:
    """Cost at which the job first reached target_mha (interpolated like qcs.eval.curves.cost_to_reach); None if
    it never did. kind="core_s" (default): core-seconds + lam * QPU-seconds (lam = 0: core-seconds alone).
    Any other kind ("qpu_s", "shots", "t") is returned alone and lam is ignored."""
    pts = points(job_rec)
    if kind != "core_s":
        return cost_to_reach(pts, target_mha, kind)
    core = cost_to_reach(pts, target_mha, "core_s")
    if core is None:
        return None
    return core + (lam * cost_to_reach(pts, target_mha, "qpu_s") if lam else 0.0)


def total_cost_at(rec: dict, targets: dict[str, float], lam: float = 0.0, kind: str = "core_s") -> float | None:
    """Sum over jobs of cost_at(target of that job); None if any job missed its target."""
    total = 0.0
    for jid, t in targets.items():
        c = cost_at(rec["jobs"][jid], t, lam, kind)
        if c is None:
            return None
        total += c
    return total


def score(rec: dict, lam: float) -> float:
    """Total core-seconds + lam * total QPU-seconds of the whole run (the sweep's selection score)."""
    return rec["totals"]["core_s"] + lam * rec["totals"]["qpu_s"]


def finite(x: float | None) -> float:
    """None (target not reached) -> +inf, so medians and minima treat it as 'worse than anything'."""
    return math.inf if x is None else float(x)
