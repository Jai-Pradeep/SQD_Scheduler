"""Evaluation tests on hand-written run directories (exact numbers, no solves)."""
import json
import math

import pytest

from qcs.eval.curves import (Point, cost_to_reach, equal_error_table, job_curves, pareto_front, run_point,
                             slowdown, timeline)
from qcs.eval.metrics import evaluate, p95


def write_run(path, errors_mha, core_per_it=10.0, limit=-100.0, policy="p", qpu=((0.0, 1000, 2.0),)):
    """A synthetic-replay run dir with one job whose best error after each iteration is errors_mha."""
    path.mkdir(parents=True, exist_ok=True)
    lines = [dict(type="run", policy=policy, jobs=[dict(job_id="j", problem="x", pool="P")])]
    for t_submit, shots, service in qpu:
        lines.append(dict(type="quantum", job_id="j", shots=shots, t_submit=t_submit, t_start=t_submit,
                          t_end=t_submit + service, wait_s=0.0, service_s=service))
    best = None
    for i, e in enumerate(errors_mha):
        energy = limit + e * 1e-3
        best = energy if best is None else min(best, energy)
        lines.append(dict(type="iteration", job_id="j", iteration=i, t_start=10.0 * i, t_end=10.0 * i + 5,
                          num_batches=2, threads_per_batch=1 + i % 2, core_seconds=core_per_it, best_energy=best))
    (path / "telemetry.jsonl").write_text("\n".join(json.dumps(x) for x in lines))
    summary = dict(policy=policy, mode="replay", makespan_s=10.0 * len(errors_mha), total_cores=4, jobs=[dict(
        job_id="j", problem="x", pool="P", arrival_s=0.0, t_done=10.0 * len(errors_mha), jct_s=10.0 * len(errors_mha),
        stop_reason="policy_stop", iterations=len(errors_mha), shots=sum(q[1] for q in qpu), best_energy=best,
        core_seconds=core_per_it * len(errors_mha), solve_seconds=0.0, prep_seconds=0.0,
        qpu_service_s=sum(q[2] for q in qpu), qpu_wait_s=0.0, peak_mem_mb=1.0, synthetic_limit=limit)])
    (path / "summary.json").write_text(json.dumps(summary))
    return path


def test_job_curves_accumulate_costs_and_errors(tmp_path):
    run = write_run(tmp_path / "r", [8.0, 4.0, 2.0], qpu=((0.0, 1000, 2.0), (12.0, 500, 1.0), (99.0, 9, 9.0)))
    pts = job_curves(run)["j"]
    assert [p.error_mha for p in pts] == pytest.approx([8.0, 4.0, 2.0])
    assert [p.core_s for p in pts] == [10.0, 20.0, 30.0]
    assert [p.qpu_s for p in pts] == [2.0, 3.0, 3.0]  # second request submitted at t=12 <= t_end of it1 (15)
    assert [p.shots for p in pts] == [1000, 1500, 1500]


def test_cost_to_reach_interpolates_in_log_error():
    pts = [Point(i, 0, c, 0, 0, 0, e) for i, (c, e) in enumerate([(10, 8.0), (20, 4.0), (30, 2.0)])]
    assert cost_to_reach(pts, 8.0) == 10
    assert cost_to_reach(pts, 4.0) == 20
    assert cost_to_reach(pts, 2 * 2 ** 0.5) == pytest.approx(25.0)  # halfway in log error between 4 and 2
    assert cost_to_reach(pts, 1.0) is None
    assert cost_to_reach(pts, 100.0) == 10
    with pytest.raises(ValueError):
        cost_to_reach(pts, 1.0, cost="nope")


def test_equal_error_uses_worst_final_error_as_common_target(tmp_path):
    a = write_run(tmp_path / "a", [8.0, 4.0, 2.0], core_per_it=10.0, policy="A")
    b = write_run(tmp_path / "b", [8.0, 3.0], core_per_it=5.0, policy="B")
    tab = equal_error_table([a, b])
    assert tab["targets"]["j"] == pytest.approx(3.0)
    assert tab["cost"][str(b)]["j"] == pytest.approx(10.0)
    # run a reaches 3 mHa between its 4 mHa (20 core-s) and 2 mHa (30 core-s) points, interpolated in log error
    assert tab["cost"][str(a)]["j"] == pytest.approx(20 + 10 * (math.log(4) - math.log(3)) / (math.log(4) - math.log(2)))
    fixed = equal_error_table([a, b], target_mha=2.0)
    assert fixed["cost"][str(b)]["j"] is None and fixed["total"][str(b)] is None
    assert fixed["total"][str(a)] == pytest.approx(30.0)


def test_pareto_front_and_p95():
    pts = [(10, 5.0), (20, 3.0), (15, 6.0), (30, 3.0), (40, 1.0)]
    assert pareto_front(pts) == [0, 1, 4]
    assert p95([]) is None and p95([1.0]) == 1.0 and p95(list(range(1, 101))) == 95


def test_slowdown_timeline_and_synthetic_reference(tmp_path):
    run = write_run(tmp_path / "r", [8.0, 4.0])
    s = json.loads((run / "summary.json").read_text())
    assert slowdown(s, {"j": 10.0}) == {"j": 2.0}
    assert slowdown(s, {}) == {"j": None}
    tl = timeline(run)
    assert [(b["t_start"], b["t_end"], b["cores"]) for b in tl] == [(0.0, 5.0, 2), (10.0, 15.0, 4)]
    ev = evaluate(run)
    assert ev["jobs"][0]["ref_kind"] == "synthetic" and ev["jobs"][0]["error_mha"] == pytest.approx(4.0)
    p = run_point(run)
    assert p["mode"] == "replay" and p["core_s"] == 20.0 and p["mean_error_mha"] == pytest.approx(4.0)
