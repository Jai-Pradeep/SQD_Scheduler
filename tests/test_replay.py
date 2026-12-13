"""Replay simulator tests. Fast: no solves; pools are loaded with numpy only.

The fixture tests/data/replay_fixture_sto6g/ is a recorded LIVE run (n2_sto6g, 2 jobs, fixed policy: 20k shots
+5k per iteration, b=200, K=2, 3 iterations, 2 cores, QPU overhead 0.2 s, 1e-6 s/shot). Hostname removed.
"""
import json
from pathlib import Path

import numpy as np
import pytest

from qcs.eval.metrics import evaluate
from qcs.policies import get_policy
from qcs.quantum import QPUConfig
from qcs.sim.energy import _isotonic_decreasing, recorded_curves
from qcs.sim.pool import SimPool, SubspaceProxy, string_stats
from qcs.sim.replay import Replay, ReplayConfig, ReplayJob, load_config, run_alone
from qcs.types import Action, PolicyError

FIXTURE = Path(__file__).parent / "data" / "replay_fixture_sto6g"
ROOT = Path(__file__).resolve().parent.parent


def fixture_setup(**cfg):
    c = ReplayConfig(total_cores=2, mem_budget_mb=1000, qpu=QPUConfig(overhead_s=0.2, per_shot_s=1e-6),
                     energy="recorded", telemetry=[str(FIXTURE)], **cfg)
    jobs = [ReplayJob("a", "n2_sto6g", "N2_1.00", seed=1), ReplayJob("b", "n2_sto6g", "N2_1.20", 0.1, seed=2)]
    pol = get_policy("fixed", initial_shots=20000, shots_per_iteration=5000, samples_per_batch=200, num_batches=2,
                     iterations=3)
    return c, jobs, pol


def test_replay_of_recorded_fixed_run_matches_iterations_shots_and_qpu(tmp_path):
    cfg, jobs, pol = fixture_setup()
    s = Replay(cfg, jobs, pol, tmp_path).run()
    rec = json.loads((FIXTURE / "summary.json").read_text())
    for a, b in zip(s["jobs"], rec["jobs"]):
        assert a["job_id"] == b["job_id"]
        assert a["iterations"] == b["iterations"] and a["shots"] == b["shots"]
        assert a["qpu_service_s"] == pytest.approx(b["qpu_service_s"])  # modeled in both
        assert a["best_energy"] == pytest.approx(b["best_energy"], abs=1e-4)  # from the recorded curve
    # same output format as the live runtime: every summary key, every telemetry line type
    assert set(rec) <= set(s) and set(rec["jobs"][0]) <= set(s["jobs"][0])
    kinds = {json.loads(x)["type"] for x in (tmp_path / "telemetry.jsonl").read_text().splitlines()}
    assert {"run", "arrival", "decision", "quantum", "iteration", "job_done"} <= kinds
    assert s["mode"] == "replay" and "MODELED" in s["classical_times"]
    # the evaluator reads replay output exactly like live output
    ev = evaluate(tmp_path)
    assert ev["totals"]["mode"] == "replay" and all(r["ref_kind"] == "fci" for r in ev["jobs"])


def test_replay_timing_is_close_to_recorded_after_warmup():
    """Classical times are modeled; documented gap: the live first iteration includes a one-time ~1 s/batch warm-up
    that replay does not model, so replay JCTs are shorter. Later iterations agree within 35%."""
    cfg, jobs, pol = fixture_setup(time_noise=0.0)
    r = Replay(cfg, jobs, pol)
    r.run()
    rec = [json.loads(x) for x in (FIXTURE / "telemetry.jsonl").read_text().splitlines()]
    rec_wall = {(x["job_id"], x["iteration"]): x["classical_wall_s"] for x in rec if x["type"] == "iteration"}
    for x in r.telemetry():
        if x["type"] == "iteration" and x["iteration"] > 0:
            assert x["classical_wall_s"] == pytest.approx(rec_wall[(x["job_id"], x["iteration"])], rel=0.35)


def test_string_stats_match_the_live_stepper():
    from qcs.sqd_step import freq_of_freq

    pool = SimPool.load("n2_sto6g", "N2_1.00")
    fa, fb, ua, ub = string_stats(pool, 5000)
    a, b = pool.alpha[:5000], pool.beta[:5000]
    va, vb = a[np.bitwise_count(a) == pool.nelec[0]], b[np.bitwise_count(b) == pool.nelec[1]]
    assert (fa, fb, ua, ub) == (freq_of_freq(va), freq_of_freq(vb), len(np.unique(va)), len(np.unique(vb)))


def test_subspace_proxy_matches_recorded_first_iteration_strings():
    """Calibration check on the fixture: strings per batch of iteration 0 (20k shots, b=200) within 2."""
    rec = {"N2_1.00": 38.0, "N2_1.20": 45.5}
    for name, want in rec.items():
        got = []
        for seed in range(10):
            px = SubspaceProxy(SimPool.load("n2_sto6g", name))
            got.append(len(px.batch(20000, 200, None, np.random.default_rng(seed))[0]))
        assert np.mean(got) == pytest.approx(want, abs=2.0)
    px = SubspaceProxy(SimPool.load("n2_sto6g", "N2_1.00"))
    s, _ = px.batch(20000, 200, 10, np.random.default_rng(0))
    assert len(s) == 10  # max_dim caps strings


def test_recorded_curve_is_nonincreasing_and_flat_outside_range():
    curves = recorded_curves([FIXTURE], {"alpha": 0.73, "s": 0.24})
    c = curves[("n2_sto6g", "N2_1.20")]
    assert np.all(np.diff(c.energy) <= 1e-12)
    assert c.mean(1e9, 0) == pytest.approx(c.energy[-1]) and c.mean(1.0, 0) == pytest.approx(c.energy[0])
    assert c.sigma_h >= 0 and c.overhead_s > 0 and c.prep_s > 0 and c.log_scale is not None
    assert list(_isotonic_decreasing(np.arange(4), np.array([3.0, 1.0, 2.0, 0.0]))) == [3.0, 1.5, 1.5, 0.0]


def test_replay_is_deterministic_per_seed():
    def run(seed):
        cfg, jobs, raw = load_config(ROOT / "configs" / "main3.toml", seed=seed)
        return Replay(cfg, jobs, get_policy("goodput")).run()
    a, b, c = run(0), run(0), run(1)
    assert a == b
    assert a != c


@pytest.mark.parametrize("name", ["fixed", "goodput", "cpu_adaptive", "pollux"])
def test_every_policy_completes_a_synthetic_replay(name, tmp_path):
    cfg, jobs, raw = load_config(ROOT / "configs" / "main3.toml")
    params = {k: v for k, v in raw["policy"].items() if k != "name"} if name == "fixed" else {}
    s = Replay(cfg, jobs, get_policy(name, **params), tmp_path).run()
    assert all(j["stop_reason"] == "policy_stop" and j["iterations"] >= 1 for j in s["jobs"])
    ev = evaluate(tmp_path)
    assert all(r["ref_kind"] == "synthetic" and r["error_mha"] >= 0 for r in ev["jobs"])


class _Greedy:
    name = "greedy_bad"

    def decide(self, ready, cluster):
        return {j.job_id: Action(request_shots=10, num_batches=cluster.free_cores + 1) for j in ready}


class _Idle:
    name = "idle"

    def decide(self, ready, cluster):
        return {}


class _NoShots:
    name = "no_shots"

    def decide(self, ready, cluster):
        return {j.job_id: Action(num_batches=1) for j in ready}


@pytest.mark.parametrize("policy", [_Greedy(), _Idle(), _NoShots()])
def test_replay_rejects_what_the_runtime_rejects(policy):
    cfg, jobs, _ = fixture_setup()
    with pytest.raises(PolicyError):
        Replay(cfg, jobs, policy).run()


def test_qpu_is_shared_fifo_and_modeled():
    cfg, jobs, pol = fixture_setup()
    r = Replay(cfg, jobs, pol)
    r.run()
    q = [x for x in r.telemetry() if x["type"] == "quantum"]
    assert all(x["service_s"] == pytest.approx(0.2 + x["shots"] * 1e-6) for x in q)
    b0 = next(x for x in q if x["job_id"] == "b")  # b arrives at 0.1 and queues behind a's 20k shots
    assert b0["t_start"] == pytest.approx(0.2 + 20000 * 1e-6) and b0["wait_s"] > 0


def test_run_alone_gives_slowdown_at_least_one():
    from qcs.eval.curves import slowdown

    cfg, jobs, raw = load_config(ROOT / "configs" / "main3.toml")
    shared = Replay(cfg, jobs, get_policy("goodput")).run()
    alone = run_alone(cfg, jobs, lambda: get_policy("goodput"))
    sd = slowdown(shared, alone)
    assert set(sd) == {j.job_id for j in jobs}
    assert all(v is not None and v > 0.9 for v in sd.values())  # sharing never makes a job much faster


# ---- energy coverage safeguard ---------------------------------------------------------------------------------------

def _small_b_policy():
    # b = 10 draws far fewer strings than the fixture's recorded b = 200 runs: subspaces fall below the recorded range
    return get_policy("fixed", initial_shots=20000, shots_per_iteration=5000, samples_per_batch=10, num_batches=2,
                      iterations=3)


def test_recorded_curve_classifies_coverage():
    from qcs.sim.energy import recorded_curves as rc
    c = next(iter(rc([FIXTURE]).values()))
    assert c.coverage(c.d_min) == "in" and c.coverage(c.d_max) == "in"
    assert c.coverage(c.d_min * 0.99) == "below" and c.coverage(c.d_max * 1.01) == "above"
    # the flat hold that coverage guards against: outside the range mean() returns the end values
    assert c.mean(c.d_min * 0.5, 0) == pytest.approx(c.mean(c.d_min, 0))
    assert c.mean(c.d_max * 2.0, 0) == pytest.approx(c.mean(c.d_max, 0))


def test_replay_refuses_energies_outside_recorded_range_by_default():
    from qcs.sim.energy import EnergyCoverageError
    cfg, jobs, _ = fixture_setup()
    assert cfg.uncovered == "refuse"
    with pytest.raises(EnergyCoverageError, match="below"):
        Replay(cfg, jobs, _small_b_policy()).run()


def test_replay_flag_mode_runs_and_counts_uncovered_batches(tmp_path):
    cfg, jobs, _ = fixture_setup(uncovered="flag")
    s = Replay(cfg, jobs, _small_b_policy(), tmp_path).run()
    assert s["uncovered"] == "flag"
    assert all(j["batches_below_coverage"] > 0 for j in s["jobs"])
    lines = [json.loads(x) for x in (tmp_path / "telemetry.jsonl").read_text().splitlines()]
    its = [x for x in lines if x["type"] == "iteration"]
    assert its and all(len(x["energy_coverage"]) == len(x["batch_dims"]) for x in its)
    n_below = sum(c == "below" for x in its for c in x["energy_coverage"])
    assert n_below == sum(j["batches_below_coverage"] for j in s["jobs"])


def test_in_range_replay_reports_full_coverage():
    cfg, jobs, pol = fixture_setup()
    r = Replay(cfg, jobs, pol)
    s = r.run()
    assert all(j["batches_below_coverage"] == 0 and j["batches_above_coverage"] == 0 for j in s["jobs"])
    assert all(set(x["energy_coverage"]) == {"in"} for x in r.telemetry() if x["type"] == "iteration")


def test_synthetic_replay_has_no_coverage_fields():
    cfg, jobs, pol = fixture_setup()
    cfg.energy = "synthetic"
    r = Replay(cfg, jobs, pol)
    s = r.run()
    assert "batches_below_coverage" not in s["jobs"][0] and "uncovered" not in s
    assert all("energy_coverage" not in x for x in r.telemetry() if x["type"] == "iteration")


def test_unknown_uncovered_mode_is_rejected():
    cfg, jobs, pol = fixture_setup(uncovered="clamp")
    with pytest.raises(ValueError, match="uncovered"):
        Replay(cfg, jobs, pol)


def test_replay_validation_runs_and_reports_coverage_and_method(tmp_path):
    """Mechanics only: the fixture is validated against ITSELF (in-sample), which says nothing about fidelity."""
    import shutil

    from qcs.eval.replay_validation import to_markdown, validate_run
    run = tmp_path / "fixture"
    shutil.copytree(FIXTURE, run)
    (run / "config.json").write_text(json.dumps(dict(
        policy=dict(name="fixed", initial_shots=20000, shots_per_iteration=5000, samples_per_batch=200,
                    num_batches=2, iterations=3),
        runtime=dict(total_cores=2, mem_budget_mb=1000), qpu=dict(overhead_s=0.2, per_shot_s=1e-6))))
    res = validate_run(run, [run], seeds=(0,), cost_model=None)
    assert set(res["jobs"]) == {"a", "b"}
    # Even replaying a run against its own telemetry can step outside the recorded d range (replay's subspace draws
    # differ from live), so validation flags such batches instead of refusing; the count must reach the report.
    flagged = 0
    for j in res["jobs"].values():
        lo, hi = j["replay"]["batches_below_coverage"], j["replay"]["batches_above_coverage"]
        assert lo >= 0 and hi >= 0 and j["strings"]
        flagged += bool(lo or hi)
    md = to_markdown([res], (0,), None)
    assert f"outside the recorded d range | {flagged} of 2" in md and "leave-one-run-out" in md
