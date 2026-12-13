"""Headroom logic on synthetic points (no runs, no reference files)."""
# STATUS: written by Dev A for the grid_v1 analysis (2026-12-12/13); not yet reviewed by Dev B, who owns qcs/eval.
import pytest

from qcs.eval.headroom import headroom, pareto


def pt(g, shots, b, K, t, err, core):
    return dict(geometry=g, shots=shots, b=b, K=K, t=t, err_mha=err, core_s=core, qpu_s=shots * 2e-4 + 2,
                time_to_result_s=core)


def test_pareto_keeps_only_improving_points():
    pts = [pt("A", 1, 1, 1, 1, 10, 1), pt("A", 1, 1, 1, 2, 12, 2), pt("A", 1, 1, 1, 3, 5, 3)]
    assert [p["err_mha"] for p in pareto(pts, "core_s")] == [10, 5]


def test_headroom_oracle_vs_shared():
    # config X cheap and good on A only; config Y good on both but expensive
    G = {"A": {("x",): pt("A", 0, 0, 0, 0, 1, 10), ("y",): pt("A", 0, 0, 0, 0, 1, 30)},
         "B": {("x",): pt("B", 0, 0, 0, 0, 9, 10), ("y",): pt("B", 0, 0, 0, 0, 1, 30)}}
    r = headroom(G, "core_s", target=2)
    assert r["shared"] == ("y",)
    assert r["oracle_cost"] == 10 + 30 and r["fixed_cost"] == 60
    assert r["headroom"] == pytest.approx(1 / 3)
    # LOO: chosen on A alone -> x, which misses on B
    assert r["loo"]["B"]["met"] is False


def test_headroom_none_when_target_unreachable():
    G = {"A": {("x",): pt("A", 0, 0, 0, 0, 5, 1)}}
    assert headroom(G, "core_s", target=1) is None


def test_observable_stop_uses_energy_only():
    from qcs.eval.headroom import observable_stop
    # energies (Ha) improve by 10, 0.05, 0.05 mHa; err_mha deliberately nonsense to prove it is not read
    es = [-1.0, -1.010, -1.01005, -1.0101, -1.02]
    curve = [dict(t=i + 1, energy=e, err_mha=float("nan")) for i, e in enumerate(es)]
    p, fired = observable_stop(curve, delta_mha=0.1, patience=2)
    assert fired and p["t"] == 4
    p, fired = observable_stop(curve, delta_mha=0.01, patience=2)
    assert not fired and p["t"] == 5
