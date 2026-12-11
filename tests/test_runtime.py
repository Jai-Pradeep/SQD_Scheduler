"""End-to-end runtime test on the tiny tutorial problem (real worker processes, ~10-20 s)."""
import json

import pytest

from qcs.policies import get_policy
from qcs.quantum import QPUConfig
from qcs.runtime import JobSpec, Runtime, RuntimeConfig
from qcs.sampling import pool_path
from qcs.types import Action, PolicyError


def _need_pools():
    if not (pool_path("n2_sto6g", "N2_1.00").exists() and pool_path("n2_sto6g", "N2_1.20").exists()):
        pytest.skip("run: python scripts/gen_pools.py --problem n2_sto6g --bonds 1.0 1.2 --shots 100000 --p-flip 0")


def test_two_jobs_fixed_policy(tmp_path):
    _need_pools()
    cfg = RuntimeConfig(total_cores=2, mem_budget_mb=1000, qpu=QPUConfig(overhead_s=0.2, per_shot_s=1e-6))
    jobs = [JobSpec("a", "n2_sto6g", "N2_1.00", seed=1), JobSpec("b", "n2_sto6g", "N2_1.20", arrival_s=0.1, seed=2)]
    pol = get_policy("fixed", initial_shots=20000, shots_per_iteration=5000, samples_per_batch=200,
                     num_batches=2, iterations=2)
    s = Runtime(cfg, jobs, pol, tmp_path, verbose=False).run()
    assert [j["iterations"] for j in s["jobs"]] == [2, 2]
    assert all(j["shots"] == 25000 for j in s["jobs"])
    lines = [json.loads(x) for x in (tmp_path / "telemetry.jsonl").read_text().splitlines()]
    kinds = {x["type"] for x in lines}
    assert {"run", "arrival", "quantum", "iteration", "job_done", "decision"} <= kinds
    its = [x for x in lines if x["type"] == "iteration"]
    assert all(x["core_seconds"] > 0 and len(x["batch_energies"]) == 2 for x in its)
    assert not any("e_ref" in x for x in lines)


class _Greedy:
    name = "greedy_bad"

    def decide(self, ready, cluster):
        return {j.job_id: Action(request_shots=10, num_batches=cluster.free_cores + 1) for j in ready}


def test_runtime_rejects_oversubscription(tmp_path):
    _need_pools()
    cfg = RuntimeConfig(total_cores=1, qpu=QPUConfig(overhead_s=0.0, per_shot_s=0.0))
    with pytest.raises(PolicyError):
        Runtime(cfg, [JobSpec("a", "n2_sto6g", "N2_1.00")], _Greedy(), tmp_path, verbose=False).run()
