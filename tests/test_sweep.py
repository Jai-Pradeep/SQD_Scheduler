"""Batch 3: sweep runner, selection rule, held-out guards, bootstrap CIs, oracle/headroom, goodput ablation switches.

Fast (no solves): replays use synthetic energy curves (mechanics only) on the main3 workload; the rest uses
hand-made records whose answers are known.
"""
import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest

from qcs.eval.oracle import headroom, oracle
from qcs.eval.stats import bootstrap_ci, paired_ratio_ci
from qcs.policies.goodput import GoodputPolicy
from qcs.types import ClusterView
from synth import make_job, make_record

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("sweep", ROOT / "scripts" / "sweep.py")
sweep = importlib.util.module_from_spec(_spec)
sys.modules["sweep"] = sweep  # dataclasses (and pickling to worker processes) look the module up by name
_spec.loader.exec_module(sweep)


def _args(tmp_path, phase, **kw):
    a = argparse.Namespace(phase=phase, energy="synthetic", telemetry=None, cost_model=None,
                           policies=["fixed", "goodput"], seeds=[0, 1], workers=1, out=str(tmp_path / phase),
                           frozen=str(tmp_path / "frozen.json"), heldout_dir=None, skip_oracle=True,
                           rerun_reason=None, overwrite_frozen=False, dry_run=True, grid=None)
    for k, v in kw.items():
        setattr(a, k, v)
    return a


# ---- grids -----------------------------------------------------------------------------------------------------------

def test_grid_sizes_and_tutorial_point():
    fixed = sweep.grid("fixed")
    assert len(fixed) == 432 and sweep.TUTORIAL_FIXED in fixed
    assert len(sweep.grid("goodput")) == 648
    assert 300 <= len(sweep.grid("pollux")) <= 650  # comparable to goodput's
    cpu = sweep.grid("cpu_adaptive", tuned_fixed=fixed[7])
    assert len(cpu) == 9
    for p in cpu:  # cpu_adaptive ablates fixed: same shots, K, b, iterations
        for k in ("initial_shots", "shots_per_iteration", "samples_per_batch", "num_batches", "iterations"):
            assert p[k] == fixed[7][k]
    with pytest.raises(ValueError):
        sweep.grid("cpu_adaptive")


# ---- the sweep runner on a tiny grid ---------------------------------------------------------------------------------

def test_tiny_tune_sweep_runs_fast_and_freezes(tmp_path):
    grid = {"fixed": [dict(sweep.TUTORIAL_FIXED), {**sweep.TUTORIAL_FIXED, "iterations": 3}],
            "goodput": [{}, {"eps_mha": 0.3}]}
    t0 = time.time()
    sweep.run(_args(tmp_path, "tune", grid=grid, policies=["fixed"]))
    assert time.time() - t0 < 5.0  # 2 points x 2 seeds (+ winners' run dirs)
    recs = [json.loads(x) for x in (tmp_path / "tune" / "runs.jsonl").read_text().splitlines()]
    assert len(recs) == 4 and not any("error" in r for r in recs)
    assert {r["seed"] for r in recs} == {0, 1}
    for r in recs:  # per-job errors and costs are kept, errors labeled as synthetic in a dry run
        assert set(r["jobs"]) == {"N2_1.00", "N2_1.30", "N2_2.00"}
        assert all(j["ref_kind"] == "synthetic" and j["curve"] for j in r["jobs"].values())
    frozen = json.loads((tmp_path / "frozen.json").read_text())
    assert frozen["dry_run"] and frozen["grid_sizes"] == {"fixed": 2} and frozen["lam"] == 1.0
    assert set(frozen["policies"]) == {"tuned_fixed", "tutorial_fixed"}
    assert frozen["tuning_seeds"] == [0, 1] and frozen["heldout_seeds"] == list(range(100, 110))
    assert "commit" in frozen and frozen["selection_rule"].startswith("Target 1.6 mHa")
    assert (tmp_path / "tune" / "winners" / "tuned_fixed" / "summary.json").exists()


def test_heldout_refuses_without_frozen_params(tmp_path):
    with pytest.raises(SystemExit, match="does not exist"):
        sweep.run(_args(tmp_path, "heldout"))


def test_heldout_runs_once_then_refuses(tmp_path):
    grid = {"fixed": [dict(sweep.TUTORIAL_FIXED)], "goodput": [{"max_iterations": 4}]}
    sweep.run(_args(tmp_path, "tune", grid=grid, seeds=[0]))
    sweep.run(_args(tmp_path, "heldout", grid=grid, seeds=[100]))
    recs = [json.loads(x) for x in (tmp_path / "heldout" / "runs.jsonl").read_text().splitlines()]
    labels = {r["label"] for r in recs}
    assert {"tutorial_fixed", "tuned_fixed", "goodput", "goodput_no_novelty", "goodput_no_batch_value",
            "goodput_no_stop_rule"} <= labels
    assert all(set(r["jobs"]) == {"N2_0.90", "N2_1.10", "N2_1.60"} for r in recs)  # held-out pools only
    assert all(j.get("slowdown") for r in recs for j in r["jobs"].values())
    assert "DRY RUN" in (tmp_path / "heldout" / "tables.md").read_text()
    with pytest.raises(SystemExit, match="ONCE"):
        sweep.run(_args(tmp_path, "heldout", grid=grid, seeds=[100], out=str(tmp_path / "again")))


def test_real_runs_refuse_synthetic_energy(tmp_path):
    with pytest.raises(SystemExit, match="synthetic"):
        sweep.run(_args(tmp_path, "tune", dry_run=False))


# ---- the selection rule ----------------------------------------------------------------------------------------------

def _rec(point, seed, errors, core, qpu=0.0, label="fixed"):
    jobs = {f"j{i}": dict(final_error_mha=e, core_s=core / len(errors), qpu_s=qpu / len(errors), shots=0, jct_s=1.0,
                          iterations=1, stop_reason="policy_stop", ref_kind="fci",
                          curve=[[0, 1.0, core / len(errors), qpu / len(errors), 0, -1.0, e]])
            for i, e in enumerate(errors)}
    return dict(label=label, policy="fixed", params={"p": point}, point=point, seed=seed,
                totals=dict(core_s=core, qpu_s=qpu, mean_error_mha=float(np.mean(errors))), jobs=jobs)


def test_selection_picks_cheapest_qualifying_point():
    recs = []
    for s in range(5):
        recs.append(_rec(0, s, [1.0, 1.2], core=100 + s))  # qualifies, expensive
        recs.append(_rec(1, s, [1.0, 1.5], core=60 + s))  # qualifies, cheapest  <- winner
        recs.append(_rec(2, s, [1.0, 3.0], core=10))  # cheapest overall but misses the target
        recs.append(_rec(3, s, [1.0, 1.0 if s < 2 else 2.0], core=20))  # misses in the median over seeds
    w = sweep.select(recs)
    assert w["params"] == {"p": 1} and w["n_qualifying"] == 2 and w["rule"].startswith("lowest score")
    # lambda matters: point 1 pays a lot of QPU time
    recs2 = [dict(r, totals={**r["totals"], "qpu_s": 100.0 if r["params"]["p"] == 1 else 0.0}) for r in recs]
    assert sweep.select(recs2, lam=1.0)["params"] == {"p": 0}
    assert sweep.select(recs2, lam=0.0)["params"] == {"p": 1}


def test_selection_falls_back_to_lowest_error_and_says_so():
    recs = [_rec(0, s, [2.0, 2.5], core=10) for s in range(3)] + [_rec(1, s, [1.9, 2.1], core=50) for s in range(3)]
    w = sweep.select(recs)
    assert w["params"] == {"p": 1} and "NO POINT QUALIFIED" in w["rule"]


def test_failed_replay_disqualifies_its_point():
    recs = [_rec(0, s, [1.0, 1.0], core=10) for s in range(3)] + [_rec(1, s, [1.0, 1.0], core=50) for s in range(3)]
    recs[0] = dict(label="fixed", policy="fixed", params={"p": 0}, point=0, seed=0, error="PolicyError: boom")
    assert sweep.select(recs)["params"] == {"p": 1}


# ---- statistics ------------------------------------------------------------------------------------------------------

def test_bootstrap_ci_covers_known_median():
    p, lo, hi = bootstrap_ci(list(range(1, 102)))
    assert p == 51 and lo < 51 < hi
    rng = np.random.default_rng(1)
    covered = 0
    for _ in range(100):  # samples of 15 from a distribution with median 0
        _, lo, hi = bootstrap_ci(rng.normal(0, 1, 15), n=1000, seed=int(rng.integers(1e9)))
        covered += lo <= 0 <= hi
    assert covered >= 88  # nominal 95%; percentile bootstrap undercovers a little at n = 15
    assert bootstrap_ci([3.0]) == (3.0, 3.0, 3.0)
    with pytest.raises(ValueError):
        bootstrap_ci([1.0, float("nan")])


def test_bootstrap_ci_keeps_misses_as_infinite():
    p, lo, hi = bootstrap_ci([1.0, 2.0, np.inf, np.inf, np.inf])
    assert np.isinf(p) and np.isinf(hi) and np.isfinite(lo)
    p, _, _ = bootstrap_ci([1.0, 2.0, 3.0, np.inf, np.inf])
    assert p == 3.0


def test_paired_ratio_ci():
    a, b = [9, 18, 27, 36, 45], [10, 20, 30, 40, 50]
    assert paired_ratio_ci(a, b) == pytest.approx((0.9, 0.9, 0.9))
    with pytest.raises(ValueError):
        paired_ratio_ci([1, 2], [1])


# ---- oracle and headroom ----------------------------------------------------------------------------------------------

def _orec(point, seed, cost_a, cost_b, err=1.6):  # ends exactly at 1.6: cost to reach it = c
    def job(c):
        return dict(final_error_mha=err, core_s=c, qpu_s=0.0, shots=0, jct_s=1.0, iterations=2, stop_reason="x",
                    ref_kind="fci", curve=[[0, 1.0, c / 2, 0.0, 0, -1.0, 10.0], [1, 2.0, c, 0.0, 0, -1.0, err]])
    return dict(label="fixed_grid", policy="fixed", params={"p": point}, point=point, seed=seed,
                totals=dict(core_s=cost_a + cost_b, qpu_s=0.0), jobs={"A": job(cost_a), "B": job(cost_b)})


def test_oracle_picks_best_point_per_job_and_headroom():
    recs = []
    for s in range(5):
        recs.append(_orec(0, s, 10 + s, 100 + s))  # good for A
        recs.append(_orec(1, s, 50 + s, 20 + s))  # good for B
        recs.append(_orec(2, s, 30 + s, 40 + s))  # tuned fixed: best single point overall (70 + 2s)
    tg = {"A": 1.6, "B": 1.6}
    o = oracle(recs, tg, lam=0.0)
    assert o["per_job"]["A"]["params"] == {"p": 0} and o["per_job"]["B"]["params"] == {"p": 1}
    assert o["total"] == pytest.approx(12 + 22)  # medians over seeds 0..4
    h = headroom(recs, {"p": 2}, tg, lam=0.0, n_boot=500)
    assert h["tuned_total"] == pytest.approx(32 + 42)
    assert h["headroom"] == pytest.approx((74 - 34) / 74)
    assert h["ci"][0] <= h["headroom"] <= h["ci"][1] and h["undefined_frac"] == 0.0


def test_headroom_undefined_when_tuned_misses_target():
    recs = [_orec(0, s, 10, 10) for s in range(3)] + [_orec(1, s, 5, 5, err=3.0) for s in range(3)]
    h = headroom(recs, {"p": 1}, {"A": 1.6, "B": 1.6}, lam=0.0, n_boot=100)
    assert h["headroom"] is None and h["tuned_total"] is None and h["oracle_total"] == pytest.approx(20)


# ---- goodput ablation switches: each changes only its component ------------------------------------------------------

CLUSTER = ClusterView(now=0.0, total_cores=6, free_cores=6, mem_budget_mb=5000.0, free_mem_mb=5000.0)
FREQ = (400, 80, 30, 10, 5, 3, 2, 1, 1, 1)  # many singletons: novelty says "ask for more shots"


def _job(iters, shots=20_000, energies=None):
    energies = energies or [-109.0 + 0.010 * 0.5 ** t for t in range(iters)]
    hist = [make_record("a", t, [e, e + 0.0005], best=min(energies[:t + 1]), shots=shots) for t, e in
            enumerate(energies[:iters])]
    return make_job("a", shots=shots, freq_a=FREQ, n_unique=(300, 300), history=hist)


def test_full_policy_is_the_default():
    p = GoodputPolicy()
    assert p.use_novelty and p.use_batch_value and p.use_stop_rule
    job = _job(2)
    assert GoodputPolicy().decide([job], CLUSTER) == GoodputPolicy(use_novelty=True, use_batch_value=True,
                                                                     use_stop_rule=True).decide([job], CLUSTER)


def test_no_novelty_follows_fixed_schedule_without_good_toulmin(monkeypatch):
    import qcs.policies.goodput as g

    def boom(*a, **k):
        raise AssertionError("Good-Toulmin must not decide shots when use_novelty=False")

    full = GoodputPolicy().decide([_job(2)], CLUSTER)["a"]
    assert full.request_shots > 0  # the full policy asks for shots on this novelty-rich job
    monkeypatch.setattr(g, "job_new_strings", boom)
    pol = GoodputPolicy(use_novelty=False, shots_per_iteration=10_000)
    act = pol.decide([_job(2, shots=20_000)], CLUSTER)["a"]  # schedule: 20k + 2 * 10k = 40k before iteration 2
    assert act.request_shots == 20_000 and act.cores == 0  # waits for its scheduled shots, like fixed
    act = pol.decide([_job(2, shots=40_000)], CLUSTER)["a"]
    assert act.request_shots == 0 and act.cores > 0  # on schedule: solves, never prefetches
    act = GoodputPolicy(use_novelty=False).decide([_job(2)], CLUSTER)["a"]  # shots_per_iteration = 0
    assert act.request_shots == 0 and act.cores > 0


def test_no_batch_value_keeps_one_batch_after_first_iteration():
    rng = np.random.default_rng(0)
    for _ in range(50):
        free = int(rng.integers(1, 9))
        cl = ClusterView(now=0.0, total_cores=8, free_cores=free, mem_budget_mb=5000.0, free_mem_mb=5000.0)
        it = int(rng.integers(1, 5))
        act = GoodputPolicy(use_batch_value=False, min_marginal_frac=0.0).decide([_job(it)], cl).get("a")
        if act is not None and act.cores:
            assert act.num_batches == 1
    first = GoodputPolicy(use_batch_value=False).decide([_job(0)], CLUSTER)["a"]
    assert first.num_batches == 2  # the first iteration still measures the batch spread
    # threads are still adapted: with spare cores and a permissive guard, p grows
    act = GoodputPolicy(use_batch_value=False, min_marginal_frac=0.0).decide([_job(2)], CLUSTER)["a"]
    assert act.threads_per_batch > 1


def test_no_stop_rule_runs_to_max_iterations():
    flat = [-109.0] * 4  # no gain: the stop rule fires
    job = _job(4, energies=flat)
    assert GoodputPolicy().decide([job], CLUSTER)["a"].stop
    pol = GoodputPolicy(use_stop_rule=False, max_iterations=5)
    assert not pol.decide([job], CLUSTER)["a"].stop
    assert pol.decide([_job(5, energies=flat + [-109.0])], CLUSTER)["a"].stop  # iteration cap still applies


def test_coverage_refusals_are_counted_separately_and_never_win():
    recs = [_rec(0, s, [1.0, 1.0], core=10) for s in range(3)] + [_rec(1, s, [1.0, 1.2], core=50) for s in range(3)]
    recs[1] = dict(label="fixed", policy="fixed", params={"p": 0}, point=0, seed=1,
                   error="EnergyCoverageError: N2_1.00 iteration 0: subspace dims [9] are ['below'] the range")
    w = sweep.select(recs)
    assert w["params"] == {"p": 1}  # the cheaper point cannot be scored on one seed, so it cannot qualify
    assert w["n_coverage_refused_points"] == 1 and w["n_failed_points"] == 1
    assert sweep.is_coverage_refusal(recs[1]) and not sweep.is_coverage_refusal(recs[0])
