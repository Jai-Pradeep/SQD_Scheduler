"""pollux: Pollux-lite baseline (after Qiao et al., OSDI 2021), adapted to SQD.

What is reproduced from Pollux:
  * goodput = throughput x statistical efficiency. Here throughput(p) = 1 / T(p) iterations per second (cost model)
    and efficiency = new-string yield per shot (Good-Turing missing mass), the SQD analogue of gradient-noise
    efficiency.
  * Per-job SPEEDUP normalised to a fair share, and cluster FITNESS = generalised mean of speedups with a fairness
    exponent rho (Pollux default rho = -1, which favours equalising speedups):
        SPEEDUP_j(p) = GOODPUT_j(p) / GOODPUT_j(p_fair) = T_j(p_fair) / T_j(p)
    Efficiency does not depend on threads, so it cancels in the speedup; it acts through the "batch size"
    decision, which here is how many shots to request (next point).
  * Co-adapted "batch size": before each iteration request shot_growth * current shots while the efficiency
    (missing mass) is >= min_efficiency; stop sampling below it. No Good-Toulmin, no convergence model.
  * Cores are maximised greedily: each extra thread goes to the job with the largest FITNESS increase per core,
    with the same marginal-efficiency guard as the other adaptive policies (min_marginal_frac).

What is NOT reproduced: Pollux's online fitting of a throughput model (we use the shared cost model), its
re-allocation of running jobs (SQD iterations cannot be resized mid-solve), and its genetic-algorithm optimiser.
Pollux does not decide when a job ends: like `fixed`, jobs stop after `iterations` iterations, and K is fixed.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from qcs.models.cost import CostModel
from qcs.models.novelty import job_missing_mass
from qcs.policies._common import Plan, cost_view, mem_reserve, nothing_running, solve_action
from qcs.types import Action, ClusterView, JobView


@dataclass
class PolluxPolicy:
    initial_shots: int = 20_000
    shot_growth: float = 0.5
    min_efficiency: float = 0.002  # same value as goodput's tau_missing_mass, so sampling stops on the same signal
    samples_per_batch: int = 1000
    num_batches: int = 2
    max_dim: int | None = None
    iterations: int = 5
    rho: float = -1.0  # fairness exponent of the generalised mean (Pollux default)
    max_threads: int = 4
    min_marginal_frac: float = 0.5
    mem_safety: float = 1.5
    cost_model: str | None = None
    name: str = "pollux"
    _cm: CostModel = field(init=False, repr=False)

    def __post_init__(self):
        self._cm = CostModel.load(self.cost_model)

    def _fitness_term(self, speedup: float) -> float:
        """Contribution of one job to the (monotone transform of the) generalised mean: s^rho / rho, or log s."""
        return math.log(speedup) if self.rho == 0 else speedup ** self.rho / self.rho

    def decide(self, ready: list[JobView], cluster: ClusterView) -> dict[str, Action]:
        actions: dict[str, Action] = {}
        free_c, free_m = cluster.free_cores, cluster.free_mem_mb
        k = max(1, min(self.num_batches, cluster.total_cores))  # K > total cores could never run
        n_jobs = len({j.job_id for j in ready} | {r.job_id for r in cluster.running})
        p_fair = max(1, cluster.total_cores // max(1, n_jobs) // k)
        plans: dict[str, Plan] = {}
        shots: dict[str, int] = {}
        for job in sorted(ready, key=lambda j: (j.arrival, j.job_id)):
            if job.iterations >= self.iterations:
                actions[job.job_id] = Action(stop=True)
                continue
            if job.shots_available == 0:
                left = job.shots_remaining_in_pool
                actions[job.job_id] = Action(request_shots=min(self.initial_shots, left)) if left else Action(stop=True)
                continue
            if job.shots_remaining_in_pool > 0 and job_missing_mass(job) >= self.min_efficiency:
                shots[job.job_id] = min(job.shots_remaining_in_pool, max(1, int(self.shot_growth * job.shots_available)))
            v = cost_view(self._cm, job, self.max_dim)
            mem = mem_reserve(self._cm, v.strings, k, 1, self.mem_safety)
            if k <= free_c and mem <= free_m:
                plans[job.job_id] = Plan(v, k, 1, mem)
                free_c, free_m = free_c - k, free_m - mem
            elif not plans and nothing_running(cluster) and k <= free_c and free_m > 0:
                plans[job.job_id] = Plan(v, k, 1, min(mem, free_m))  # liveness
                free_c, free_m = free_c - k, free_m - plans[job.job_id].mem

        def speedup(pl: Plan, p: int) -> float:
            return pl.view.seconds(p_fair) / pl.view.seconds(p)

        while True:
            best = None
            for jid, pl in plans.items():
                if pl.p >= self.max_threads or pl.k > free_c:
                    continue
                mem = mem_reserve(self._cm, pl.view.strings, pl.k, pl.p + 1, self.mem_safety)
                if mem - pl.mem > free_m:
                    continue
                s0, s1 = speedup(pl, pl.p), speedup(pl, pl.p + 1)
                if (s1 - s0) / pl.k < self.min_marginal_frac * s0 / pl.cores:
                    continue
                gain = (self._fitness_term(s1) - self._fitness_term(s0)) / pl.k
                if best is None or gain > best[0]:
                    best = (gain, jid, mem)
            if best is None:
                break
            _, jid, mem = best
            pl = plans[jid]
            free_c -= pl.k
            free_m -= mem - pl.mem
            plans[jid] = Plan(pl.view, pl.k, pl.p + 1, mem)

        for job in ready:
            jid = job.job_id
            if jid in plans:
                actions[jid] = solve_action(plans[jid], self.samples_per_batch, self.max_dim, shots.get(jid, 0))
            elif shots.get(jid, 0) > 0:
                actions[jid] = Action(request_shots=shots[jid])
        return actions


POLICY = PolluxPolicy
