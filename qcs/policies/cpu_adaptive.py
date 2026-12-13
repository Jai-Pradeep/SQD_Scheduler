"""cpu_adaptive: the `fixed` baseline with ONLY the threads adapted. Ablation of the core-allocation component.

Shots, K, b, max_dim and the iteration count are exactly as in `fixed` (same defaults, same parameters), and so
is first-come-first-served admission: each job, in arrival order, gets K batches of 1 thread if K cores are free.
Then spare cores are given greedily as "+1 thread for every batch of one job" (costs K cores) to the job with
the largest increase in iteration speed 1 / T(p) per extra core, where T(p) is the cost model's predicted
iteration time. An option is taken only if its marginal speed per core is >= min_marginal_frac times the job's
current average speed per core (same guard as goodput, so both use spare cores under the same rule).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from qcs.models.cost import CostModel
from qcs.policies._common import Plan, cost_view, mem_reserve, nothing_running, solve_action
from qcs.types import Action, ClusterView, JobView


@dataclass
class CpuAdaptivePolicy:
    initial_shots: int = 20_000
    shots_per_iteration: int = 0
    samples_per_batch: int = 1000
    num_batches: int = 2
    max_dim: int | None = None
    iterations: int = 5
    max_threads: int = 4
    min_marginal_frac: float = 0.5
    mem_safety: float = 1.5
    cost_model: str | None = None
    name: str = "cpu_adaptive"
    _cm: CostModel = field(init=False, repr=False)

    def __post_init__(self):
        self._cm = CostModel.load(self.cost_model)

    def decide(self, ready: list[JobView], cluster: ClusterView) -> dict[str, Action]:
        actions: dict[str, Action] = {}
        free_c, free_m = cluster.free_cores, cluster.free_mem_mb
        plans: dict[str, Plan] = {}
        k = max(1, min(self.num_batches, cluster.total_cores))  # K > total cores could never run
        for job in sorted(ready, key=lambda j: (j.arrival, j.job_id)):
            if job.iterations >= self.iterations:
                actions[job.job_id] = Action(stop=True)
                continue
            missing = self.initial_shots + self.shots_per_iteration * job.iterations - job.shots_available
            if missing > 0 and job.shots_remaining_in_pool > 0:
                actions[job.job_id] = Action(request_shots=missing)
                continue
            if job.shots_available == 0:  # pool empty and no shots: nothing can ever run
                actions[job.job_id] = Action(stop=True)
                continue
            v = cost_view(self._cm, job, self.max_dim)
            mem = mem_reserve(self._cm, v.strings, k, 1, self.mem_safety)
            if k <= free_c and mem <= free_m:
                plans[job.job_id] = Plan(v, k, 1, mem)
                free_c, free_m = free_c - k, free_m - mem
            elif not plans and not actions and nothing_running(cluster) and k <= free_c and free_m > 0:
                plans[job.job_id] = Plan(v, k, 1, min(mem, free_m))  # liveness: memory model may be pessimistic
                free_c, free_m = free_c - k, free_m - plans[job.job_id].mem

        while True:
            best = None
            for jid, pl in plans.items():
                if pl.p >= self.max_threads or pl.k > free_c:
                    continue
                mem = mem_reserve(self._cm, pl.view.strings, pl.k, pl.p + 1, self.mem_safety)
                if mem - pl.mem > free_m:
                    continue
                cur = 1.0 / pl.view.seconds(pl.p)
                mu = (1.0 / pl.view.seconds(pl.p + 1) - cur) / pl.k
                if mu < self.min_marginal_frac * cur / pl.cores:
                    continue
                if best is None or mu > best[0]:
                    best = (mu, jid, mem)
            if best is None:
                break
            _, jid, mem = best
            pl = plans[jid]
            free_c -= pl.k
            free_m -= mem - pl.mem
            plans[jid] = Plan(pl.view, pl.k, pl.p + 1, mem)

        for jid, pl in plans.items():
            actions[jid] = solve_action(pl, self.samples_per_batch, self.max_dim)
        return actions


POLICY = CpuAdaptivePolicy
