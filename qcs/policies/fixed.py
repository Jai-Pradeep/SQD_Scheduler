"""Fixed-settings baseline: what a user does today. Same settings for every job, first-come first-served cores.

Defaults follow the IBM SQD tutorial where they apply (samples_per_batch=1000, num_batches=2, 5 iterations).
"tuned fixed" = this policy with parameters chosen by a grid search on the TUNING split only.
"""
from __future__ import annotations

from dataclasses import dataclass

from qcs.types import Action, ClusterView, JobView


@dataclass
class FixedPolicy:
    initial_shots: int = 20_000
    shots_per_iteration: int = 0  # extra shots before each later iteration
    samples_per_batch: int = 1000
    num_batches: int = 2
    threads_per_batch: int = 1
    max_dim: int | None = None
    iterations: int = 5
    energy_tol: float | None = None  # stop early when |E_t - E_{t-1}| < energy_tol (Hartree)
    mem_reserve_mb: float = 0.0
    name: str = "fixed"

    def _target_shots(self, job: JobView) -> int:
        return self.initial_shots + self.shots_per_iteration * job.iterations

    def decide(self, ready: list[JobView], cluster: ClusterView) -> dict[str, Action]:
        actions: dict[str, Action] = {}
        free_cores, free_mem = cluster.free_cores, cluster.free_mem_mb
        for job in sorted(ready, key=lambda j: (j.arrival, j.job_id)):
            h = job.history
            converged = (self.energy_tol is not None and len(h) >= 2
                         and abs(h[-1].energy - h[-2].energy) < self.energy_tol)
            if job.iterations >= self.iterations or converged:
                actions[job.job_id] = Action(stop=True)
                continue
            missing = self._target_shots(job) - job.shots_available
            if missing > 0 and job.shots_remaining_in_pool > 0:
                actions[job.job_id] = Action(request_shots=missing)
                continue
            if job.shots_available == 0:  # pool exhausted before any shot arrived: a solve would have 0 shots
                actions[job.job_id] = Action(stop=True)
                continue
            # Clip to the machine so that K*p > total_cores cannot wait forever (deadlock). Configs with
            # K*p <= total_cores (every real config so far, grid_v1 included) are unaffected.
            p = min(self.threads_per_batch, cluster.total_cores)
            k = max(1, min(self.num_batches, cluster.total_cores // p))
            cores = k * p
            if cores <= free_cores and self.mem_reserve_mb <= free_mem:
                actions[job.job_id] = Action(samples_per_batch=self.samples_per_batch, num_batches=k,
                                             threads_per_batch=p, max_dim=self.max_dim,
                                             mem_reserve_mb=self.mem_reserve_mb)
                free_cores -= cores
                free_mem -= self.mem_reserve_mb
        return actions


POLICY = FixedPolicy
