"""Unit tests for qcs/models on synthetic data (plus one deterministic check on the TUNING pools). Fast: < 2 s."""
import json
import math

import numpy as np
import pytest

from qcs import DATA
from qcs.models.batches import c_k, expected_min, gain_more_batches, mean_std, recent_sigma
from qcs.models.convergence import StopRule, gain_ratio, gains_mha, next_gain, remaining_gain
from qcs.models.cost import CostModel, fit_memory, fit_time, predict_dim, predict_strings
from qcs.models.novelty import good_toulmin, job_missing_mass, job_new_strings, missing_mass
from synth import make_job, make_record


def freq(values, k_max=10):
    _, counts = np.unique(values, return_counts=True)
    return tuple(int(x) for x in np.bincount(counts, minlength=k_max + 1)[1:k_max + 1])


# ---- novelty ------------------------------------------------------------------------------------------------

def test_missing_mass_and_gt_edge_cases():
    assert missing_mass((5, 2), 100) == 0.05
    assert missing_mass((), 0) == 1.0
    assert good_toulmin((5, 2, 1), 100, 0) == 0.0
    assert good_toulmin((5, 2, 1), 0, 30) == 30.0
    # t = 1: n1 - n2 + n3
    assert good_toulmin((5, 2, 1), 100, 100) == pytest.approx(4.0)
    # t is clipped to t_max = 1
    assert good_toulmin((5, 2, 1), 100, 500) == good_toulmin((5, 2, 1), 100, 100)
    # never negative
    assert good_toulmin((1, 9), 100, 100) == 0.0


@pytest.mark.parametrize("t,tol", [(0.25, 0.05), (0.5, 0.05), (1.0, 0.10)])
def test_good_toulmin_unbiased_on_zipf(t, tol):
    """Average prediction over many Zipf samples matches the average realised number of new strings."""
    rng = np.random.default_rng(0)
    support = 3000
    p = 1.0 / np.arange(1, support + 1) ** 1.1
    p /= p.sum()
    n = 5000
    m = int(t * n)
    pred, act = [], []
    for _ in range(200):
        draws = rng.choice(support, size=n + m, p=p)
        pred.append(good_toulmin(freq(draws[:n]), n, m))
        act.append(len(np.unique(draws)) - len(np.unique(draws[:n])))
    assert np.mean(pred) == pytest.approx(np.mean(act), rel=tol)


def test_missing_mass_matches_new_string_probability_on_zipf():
    rng = np.random.default_rng(1)
    p = 1.0 / np.arange(1, 2001) ** 1.2
    p /= p.sum()
    mm, true = [], []
    for _ in range(200):
        draws = rng.choice(len(p), size=3000, p=p)
        mm.append(missing_mass(freq(draws), len(draws)))
        true.append(p[np.setdiff1d(np.arange(len(p)), draws)].sum())
    assert np.mean(mm) == pytest.approx(np.mean(true), rel=0.05)


def test_good_toulmin_on_tuning_pools():
    """Deterministic check on real LUCJ+noise samples (TUNING geometries only): summed over pools and sample sizes,
    the prediction for m = n/2 more shots is within 25% of the realised number of new valid alpha strings."""
    split = json.loads((DATA / "n2_cas12" / "split.json").read_text())
    pred = act = 0.0
    for problem in ("n2_cas12", "n2_631g_fc"):
        for pool in split["tuning"]:
            z = np.load(DATA / problem / "pools" / f"{pool}.npz")
            na = int(z["nelec"][0])
            a = z["alpha"].astype(np.int64)
            for n in (5000, 10000, 20000):
                m = n // 2
                v1, v2 = a[:n], a[:n + m]
                v1, v2 = v1[np.bitwise_count(v1) == na], v2[np.bitwise_count(v2) == na]
                pred += good_toulmin(freq(v1), n, m)
                act += len(np.unique(v2)) - len(np.unique(v1))
    assert pred == pytest.approx(act, rel=0.25)


def test_job_level_novelty_uses_both_spins():
    job = make_job("a", shots=1000, freq_a=(10, 2), freq_b=(30, 1))
    assert job_missing_mass(job) == pytest.approx(0.03)
    assert job_new_strings(job, 1000) == pytest.approx((10 - 2) + (30 - 1))


# ---- batches ------------------------------------------------------------------------------------------------

def test_c_k_matches_known_values():
    known = {1: 0.0, 2: 0.5642, 3: 0.8463, 4: 1.0294, 5: 1.1630, 8: 1.4236}
    for k, v in known.items():
        assert c_k(k) == pytest.approx(v, abs=1e-4)
    assert c_k(2) == pytest.approx(1 / math.sqrt(math.pi), abs=1e-9)


def test_expected_min_matches_simulation():
    rng = np.random.default_rng(2)
    mu, sigma = -100.0, 0.003
    sims = rng.normal(mu, sigma, size=(200_000, 4)).min(axis=1)
    assert expected_min(mu, sigma, 4) == pytest.approx(sims.mean(), abs=2e-5)
    assert gain_more_batches(sigma, 2, 4) == pytest.approx(sigma * (c_k(4) - c_k(2)))


def test_sigma_from_k2_iterations_is_recovered_by_pooling():
    rng = np.random.default_rng(3)
    sigma = 0.002
    hist = [make_record("a", i, rng.normal(-1.0, sigma, size=2)) for i in range(200)]
    assert recent_sigma(hist, window=200) == pytest.approx(sigma, rel=0.1)
    assert recent_sigma([make_record("a", 0, [-1.0])]) is None
    assert mean_std([1.0])[1] is None
    # pooling formula: equal K -> mean of variances
    h = [make_record("a", 0, [0.0, 2.0]), make_record("a", 1, [0.0, 4.0])]
    assert recent_sigma(h) == pytest.approx(math.sqrt((2.0 + 8.0) / 2))


# ---- convergence --------------------------------------------------------------------------------------------

def geometric_curve(r=0.6, a_mha=20.0, e_inf=-109.0, n=10, noise_mha=0.0, seed=0):
    rng = np.random.default_rng(seed)
    e = e_inf + (a_mha * r ** np.arange(n) + rng.normal(0, noise_mha, n)) * 1e-3
    return list(np.minimum.accumulate(e)), e_inf


def test_gain_ratio_and_remaining_on_geometric_curve():
    best, e_inf = geometric_curve(r=0.6)
    g = gains_mha(best)
    assert gain_ratio(g) == pytest.approx(0.6)
    # remaining gain after the last iteration equals the true distance to the limit
    assert remaining_gain(g) == pytest.approx((best[-1] - e_inf) * 1e3, rel=1e-6)
    assert next_gain(g, r_prior=0.5) == pytest.approx(g[-1] * 0.6)
    assert next_gain([], 0.5) is None
    assert next_gain([4.0], 0.5) == pytest.approx(2.0)  # one gain: prior ratio


def test_gain_ratio_edge_cases():
    assert gain_ratio([1.0]) is None
    assert gain_ratio([0.0, 0.0]) == 0.0  # stalled
    assert gain_ratio([0.0, 1.0]) is None  # undefined pair skipped
    assert gain_ratio([1.0, 2.0, 4.0]) == 0.95  # growing gains clipped
    assert gain_ratio([4.0, 2.0, 1.0, 0.5, 0.25]) == pytest.approx(0.5)


def test_stop_rule_converged_not_early():
    rule = StopRule(eps_mha=0.5, patience=2, tau=0.002)
    best, e_inf = geometric_curve(r=0.6, a_mha=20.0, n=15)
    stop_at = next(t for t in range(1, 16) if rule.check(best[:t], missing_mass=0.1))
    true_remaining = (best[stop_at - 1] - e_inf) * 1e3
    assert true_remaining < 0.5  # never stops while the true remaining gain is >= eps
    # and not much later than necessary: one iteration earlier still had >= eps left or patience not met
    assert stop_at <= 1 + next(t for t in range(1, 16) if (best[t - 1] - e_inf) * 1e3 < 0.5) + rule.patience


def test_stop_rule_with_noise_and_saturation():
    rule = StopRule()
    for seed in range(20):
        best, e_inf = geometric_curve(r=0.6, a_mha=20.0, n=15, noise_mha=0.05, seed=seed)
        t = next((t for t in range(1, 16) if rule.check(best[:t], 0.1)), None)
        assert t is not None and (best[t - 1] - e_inf) * 1e3 < 1.6  # stops within chemical accuracy of the limit
    # saturated: sampling exhausted and last gain negligible, even before a ratio exists
    assert rule.check([-1.0, -1.0001, -1.0002], missing_mass=0.001) == "saturated"
    assert rule.check([-1.0, -1.0001, -1.0002], missing_mass=0.01) is None
    assert rule.check([-1.0, -1.0001], missing_mass=0.001) is None  # one small gain is not enough (patience 2)
    assert rule.check([-1.0, -1.003, -1.0031], missing_mass=0.001) is None  # previous gain 3 mHa
    assert rule.check([-1.0], missing_mass=0.0) is None


# ---- cost ---------------------------------------------------------------------------------------------------

def test_cost_model_learns_job_scale_online():
    cm = CostModel.load()
    jc = cm.new_job()
    a, s = cm.model["time"]["alpha"], cm.model["time"]["s"]
    true = lambda d, p: 0.004 * d ** a * (s + (1 - s) / p)  # noqa: E731
    jc.observe(20_000, 2, true(20_000, 2))
    jc.observe(5_000, 1, 99.0)  # below min_dim: ignored
    assert jc.predict_seconds(60_000, 4) == pytest.approx(true(60_000, 4), rel=1e-9)


def test_cost_model_fallback_and_memory(tmp_path):
    cm = CostModel.load(tmp_path / "missing.json")
    m = cm.model["memory"]
    assert cm.predict_memory_mb(100, 1) == pytest.approx(m["m0"] + m["b"] * 100 ** m["g"])
    assert cm.predict_memory_mb(100, 3) > cm.predict_memory_mb(100, 1)


def test_fit_recovers_synthetic_parameters():
    rng = np.random.default_rng(4)
    rows = []
    for pool, scale in (("A", 0.001), ("B", 0.003)):
        for d in (10_000, 20_000, 40_000, 80_000):
            for p in (1, 2, 4, 8):
                rows.append((pool, d, p, scale * d ** 0.7 * (0.3 + 0.7 / p) * math.exp(rng.normal(0, 0.01))))
    pool, d, p, t = zip(*rows)
    alpha, s, scales = fit_time(pool, d, p, t)
    assert alpha == pytest.approx(0.7, abs=0.02) and s == pytest.approx(0.3, abs=0.02)
    assert scales["B"] / scales["A"] == pytest.approx(3.0, rel=0.05)
    n = np.array([50, 100, 200, 400] * 2, float)
    pp = np.array([1] * 4 + [4] * 4, float)
    mem = (8 + 1e-4 * n ** 2.1) * (1 + 0.02 * (pp - 1))
    fit = fit_memory(n, pp, mem)
    assert fit["g"] == pytest.approx(2.1, abs=0.05) and fit["m0"] == pytest.approx(8, abs=0.5)


def test_predict_dim_and_strings():
    fresh = make_job("a", shots=100, n_unique=(40, 50))
    assert predict_strings(fresh) == 50 and predict_dim(fresh) == 2500
    assert predict_dim(fresh, max_dim=30) == 900
    done = make_job("b", shots=100, history=[make_record("b", 0, [-1.0, -1.1], dims=(400, 900), strings=(20, 30))])
    assert predict_strings(done) == 25 and predict_dim(done) == 650
