"""Fast tests for the contract, core accounting, QPU model, policy registry, sampling layout and leakage rule."""
import re
from pathlib import Path

import numpy as np
import pytest

from qcs import ROOT
from qcs.executor import CoreSlots
from qcs.policies import get_policy
from qcs.quantum import ModeledQPU, QPUConfig
from qcs.sampling import flip_bits, to_bitstring_matrix
from qcs.types import Action, ClusterView, JobView, Policy


def test_action_cores():
    assert Action().cores == 0
    assert Action(num_batches=3, threads_per_batch=2).cores == 6
    assert Action(num_batches=0, threads_per_batch=4).cores == 0


def test_core_slots_never_oversubscribe():
    slots = CoreSlots(3, groups=[(0, 1), (2, 3), (4, 5), (6, 7)])
    assert slots.free == 3
    a = slots.allocate(2)
    assert a == (2, 4) and slots.free == 1  # physical core 0 (cpus 0,1) left for the runtime
    with pytest.raises(ValueError):
        slots.allocate(2)
    slots.release(a)
    assert slots.free == 3
    with pytest.raises(ValueError):
        CoreSlots(5, groups=[(0,), (1,)])


def test_qpu_fifo_and_modeled_times():
    qpu = ModeledQPU(QPUConfig(overhead_s=1.0, per_shot_s=0.001))
    r1 = qpu.submit("a", 1000, now=0.0)  # service 2 s
    r2 = qpu.submit("b", 1000, now=0.5)  # waits for a
    assert (r1.t_start, r1.t_end) == (0.0, 2.0)
    assert r2.wait_s == pytest.approx(1.5) and r2.service_s == pytest.approx(2.0)
    r3 = qpu.submit("c", 0, now=10.0)
    assert r3.wait_s == 0.0 and r3.service_s == pytest.approx(1.0)


def test_bitstring_layout_matches_sqd_convention():
    # alpha=0b011 (orbitals 0,1), beta=0b101 (orbitals 0,2), norb=3 -> row [b2 b1 b0 a2 a1 a0]
    m = to_bitstring_matrix(np.array([0b011]), np.array([0b101]), 3)
    assert m.tolist() == [[True, False, True, False, True, True]]


def test_flip_bits_rate():
    rng = np.random.default_rng(0)
    a = np.zeros(20000, dtype=np.int64)
    fa, _ = flip_bits(a, a.copy(), 10, 0.05, rng)
    assert np.bitwise_count(fa).mean() == pytest.approx(0.5, abs=0.03)
    same, _ = flip_bits(a, a, 10, 0.0, rng)
    assert same is a


def _view(job_id, iterations=0, shots=0):
    return JobView(job_id=job_id, problem="p", norb=4, nelec=(2, 2), arrival=0.0, shots_available=shots,
                   shots_remaining_in_pool=10**6, string_freq_alpha=(0,) * 10, string_freq_beta=(0,) * 10,
                   n_unique_alpha=0, n_unique_beta=0)


def test_fixed_policy_respects_cores_and_requests_shots_first():
    pol = get_policy("fixed", initial_shots=100, num_batches=2, threads_per_batch=2)
    assert isinstance(pol, Policy)
    cluster = ClusterView(now=0, total_cores=6, free_cores=6, mem_budget_mb=1000, free_mem_mb=1000)
    acts = pol.decide([_view("a"), _view("b")], cluster)
    assert all(a.request_shots == 100 and a.cores == 0 for a in acts.values())
    acts = pol.decide([_view("a", shots=100), _view("b", shots=100)], cluster)
    assert sum(a.cores for a in acts.values()) <= 6 and len(acts) == 1  # only one 4-core job fits in 6


def test_reference_energies_only_read_by_eval():
    """Leakage guard: no code outside qcs/eval may mention the reference files or e_ref."""
    pattern = re.compile(r"""(["'/]ref["'/]|e_ref|reference_energy)""")
    offenders = []
    for path in (ROOT / "qcs").rglob("*.py"):
        if "eval" in path.relative_to(ROOT / "qcs").parts:
            continue
        if pattern.search(path.read_text()):
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == [], f"reference energies referenced outside qcs/eval: {offenders}"
