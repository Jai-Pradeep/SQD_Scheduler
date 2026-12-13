"""Edge cases of the fixed baseline reported by Dev B (docs/batch1_review.md, section 5). Fast, no solves."""
from qcs.policies.fixed import FixedPolicy
from qcs.types import ClusterView
from synth import make_job


def _cluster(total: int, free: int | None = None) -> ClusterView:
    return ClusterView(now=0.0, total_cores=total, free_cores=total if free is None else free,
                       mem_budget_mb=1000.0, free_mem_mb=1000.0)


def test_empty_pool_without_shots_stops_instead_of_zero_shot_solve():
    job = make_job("a", shots=0, remaining=0)
    act = FixedPolicy().decide([job], _cluster(4))["a"]
    assert act.stop and act.num_batches == 0 and act.request_shots == 0


def test_k_times_p_above_total_cores_is_clipped_not_deadlocked():
    job = make_job("a", shots=20_000)
    act = FixedPolicy(num_batches=4, threads_per_batch=2).decide([job], _cluster(3))["a"]
    assert not act.stop and act.num_batches * act.threads_per_batch <= 3 and act.num_batches >= 1
    act = FixedPolicy(num_batches=1, threads_per_batch=8).decide([job], _cluster(2))["a"]
    assert (act.num_batches, act.threads_per_batch) == (1, 2)


def test_realistic_settings_unchanged():
    job = make_job("a", shots=20_000)
    act = FixedPolicy(num_batches=4, threads_per_batch=1).decide([job], _cluster(4))["a"]
    assert (act.num_batches, act.threads_per_batch) == (4, 1)
    assert FixedPolicy(num_batches=4).decide([job], _cluster(4, free=2)) == {}  # waits for cores, as before
