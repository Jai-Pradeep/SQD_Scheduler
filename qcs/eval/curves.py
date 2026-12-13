"""Progress curves, cost at equal error, Pareto fronts, slowdown and core-allocation timelines.

Works on live and replay run directories alike (same telemetry.jsonl / summary.json format).

Progress curve of a job: one point after each iteration t,
    core_s   cumulative ALLOCATED core-seconds of iterations 0..t (measured live, modeled in replay)
    qpu_s    cumulative MODELED QPU service time of every shot request SUBMITTED before iteration t ended
             (paid for, whether or not iteration t used those shots: prefetched shots count when requested)
    shots    cumulative shots requested by then
    error    best energy so far minus the reference (FCI, or the synthetic limit of a synthetic replay), mHa

Cost to reach an error target: the first point at or below the target; between the previous point and that one,
linear interpolation of cost against log(error) (errors fall roughly geometrically per iteration). None if the
job never reaches the target.

Cost at EQUAL error across runs: for each job, the target is the worst of the runs' final errors (so every run
reaches it), or a fixed target such as chemical accuracy (1.6 mHa); each run's cost to reach it is reported.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from qcs.eval.metrics import job_reference

COSTS = ("core_s", "qpu_s", "shots", "t")


@dataclass(frozen=True)
class Point:
    iteration: int
    t: float  # runtime clock when the iteration ended (time since the job arrived is t - arrival)
    core_s: float
    qpu_s: float
    shots: int
    best_energy: float
    error_mha: float | None


def read_run(run_dir: str | Path) -> tuple[dict, list[dict]]:
    run_dir = Path(run_dir)
    summary = json.loads((run_dir / "summary.json").read_text())
    lines = [json.loads(x) for x in (run_dir / "telemetry.jsonl").read_text().splitlines() if x.strip()]
    return summary, lines


def job_curves(run_dir: str | Path) -> dict[str, list[Point]]:
    return job_curves_from(*read_run(run_dir))


def job_curves_from(summary: dict, lines: list[dict]) -> dict[str, list[Point]]:
    """job_curves() on an in-memory summary and telemetry (Replay.run() and Replay.telemetry())."""
    jobs = {j["job_id"]: j for j in summary["jobs"]}
    quantum = defaultdict(list)
    for x in lines:
        if x["type"] == "quantum":
            quantum[x["job_id"]].append(x)
    out: dict[str, list[Point]] = defaultdict(list)
    core = defaultdict(float)
    for x in lines:
        if x["type"] != "iteration":
            continue
        jid = x["job_id"]
        core[jid] += x["core_seconds"]
        paid = [q for q in quantum[jid] if q["t_submit"] <= x["t_end"]]
        ref, _ = job_reference(jobs[jid])
        err = None if ref is None else (x["best_energy"] - ref) * 1e3
        out[jid].append(Point(x["iteration"], x["t_end"], core[jid], sum(q["service_s"] for q in paid),
                              sum(q["shots"] for q in paid), x["best_energy"], err))
    return dict(out)


def cost_to_reach(points: list[Point], target_mha: float, cost: str = "core_s") -> float | None:
    """Cost (core_s, qpu_s, shots or t) at which the job's error first reaches target_mha; None if never."""
    if cost not in COSTS:
        raise ValueError(f"cost must be one of {COSTS}")
    prev = None
    for p in points:
        if p.error_mha is None:
            return None
        if p.error_mha <= target_mha:
            c = getattr(p, cost)
            if prev is None or prev.error_mha <= p.error_mha:
                return float(c)
            c0 = getattr(prev, cost)
            l0, l1, lt = (math.log(max(e, 1e-9)) for e in (prev.error_mha, p.error_mha, target_mha))
            return float(c0 + (c - c0) * (l0 - lt) / (l0 - l1))
        prev = p
    return None


def equal_error_table(run_dirs: list[str | Path], target_mha: float | None = None, cost: str = "core_s") -> dict:
    """{'targets': {job: mHa}, 'cost': {run: {job: cost or None}}, 'total': {run: sum or None}}.

    target_mha=None: per job, the worst final error among the runs (every run reached it)."""
    curves = {str(r): job_curves(r) for r in run_dirs}
    job_ids = sorted(set().union(*[c.keys() for c in curves.values()]))
    targets = {}
    for jid in job_ids:
        if target_mha is not None:
            targets[jid] = target_mha
        else:
            finals = [c[jid][-1].error_mha for c in curves.values() if c.get(jid) and c[jid][-1].error_mha is not None]
            targets[jid] = max(finals) if finals else None
    table, total = {}, {}
    for run, c in curves.items():
        row = {jid: (cost_to_reach(c[jid], targets[jid], cost) if c.get(jid) and targets[jid] is not None else None)
               for jid in job_ids}
        table[run] = row
        total[run] = None if any(v is None for v in row.values()) else sum(row.values())
    return dict(targets=targets, cost=table, total=total, cost_kind=cost)


def pareto_front(points: list[tuple[float, float]]) -> list[int]:
    """Indices of the non-dominated (cost, error) points (lower is better on both), sorted by cost."""
    order = sorted(range(len(points)), key=lambda i: (points[i][0], points[i][1]))
    front, best = [], math.inf
    for i in order:
        if points[i][1] < best:
            front.append(i)
            best = points[i][1]
    return front


def slowdown(shared_summary: dict, alone_jct: dict[str, float]) -> dict[str, float | None]:
    """JCT when sharing the machine / JCT when alone, per job (alone JCTs from qcs.sim.replay.run_alone)."""
    out = {}
    for j in shared_summary["jobs"]:
        a = alone_jct.get(j["job_id"])
        out[j["job_id"]] = None if not a or j["jct_s"] is None else j["jct_s"] / a
    return out


def timeline(run_dir: str | Path) -> list[dict]:
    """One bar per iteration: job, t_start, t_end, cores = K * threads (prep included; cores are released per
    batch, so the bar is an upper bound on allocation near its end)."""
    _, lines = read_run(run_dir)
    return [dict(job_id=x["job_id"], iteration=x["iteration"], t_start=x["t_start"], t_end=x["t_end"],
                 cores=x["num_batches"] * x["threads_per_batch"], k=x["num_batches"], p=x["threads_per_batch"])
            for x in lines if x["type"] == "iteration"]


def run_point(run_dir: str | Path) -> dict:
    """Totals used by Pareto plots: total core-s, QPU-s, shots, mean and max final error, mean/p95 JCT."""
    from qcs.eval.metrics import evaluate

    return _point(evaluate(Path(run_dir)))


def run_point_from(summary: dict, run: str = "<in memory>") -> dict:
    """run_point() on an in-memory summary."""
    from qcs.eval.metrics import evaluate_summary

    return _point(evaluate_summary(summary, run))


def _point(ev: dict) -> dict:
    errs = [r["error_mha"] for r in ev["jobs"] if r["error_mha"] is not None]
    t = ev["totals"]
    return dict(run=ev["run"], policy=t["policy"], mode=t["mode"], core_s=t["core_seconds"],
                qpu_s=t["qpu_service_s"], shots=t["shots"], makespan_s=t["makespan_s"],
                mean_error_mha=sum(errs) / len(errs) if errs else None,
                max_error_mha=max(errs) if errs else None, mean_jct_s=t["mean_jct_s"], p95_jct_s=t["p95_jct_s"],
                ref_kinds=sorted({r["ref_kind"] for r in ev["jobs"]}))
