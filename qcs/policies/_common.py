"""Helpers shared by the adaptive policies (goodput, cpu_adaptive, pollux). Not a policy itself (no POLICY).

Plan: the (K batches, p threads) a policy intends to give one job this round, plus what it predicts that costs.
"""
from __future__ import annotations

from dataclasses import dataclass

from qcs.models.cost import CostModel, JobCost, predict_dim, predict_strings
from qcs.types import Action, ClusterView, JobView

# Floor on predicted solve time so a tiny problem never divides by ~0.
MIN_SOLVE_S = 1e-3


@dataclass
class JobCostView:
    """What the cost model predicts for one job's next iteration."""

    job: JobView
    cost: JobCost
    dim: float
    strings: float
    prep_s: float  # last measured recovery+subsampling time (threads do not speed it up)

    def seconds(self, p: int) -> float:
        """Predicted wall time of one iteration with p threads per batch (batches run in parallel)."""
        return max(MIN_SOLVE_S, self.cost.predict_seconds(self.dim, p)) + self.prep_s


def cost_view(cm: CostModel, job: JobView, max_dim: int | None) -> JobCostView:
    prep = job.history[-1].prep_s if job.history else 0.0
    return JobCostView(job, cm.for_job(job), predict_dim(job, max_dim), predict_strings(job, max_dim), prep)


def mem_reserve(cm: CostModel, strings: float, k: int, p: int, safety: float) -> float:
    """Memory to reserve for k batches of p threads each: k * predicted peak per batch * safety."""
    return k * cm.predict_memory_mb(strings, p) * safety


@dataclass
class Plan:
    view: JobCostView
    k: int
    p: int
    mem: float

    @property
    def cores(self) -> int:
        return self.k * self.p


def nothing_running(cluster: ClusterView) -> bool:
    return not cluster.running


def solve_action(plan: Plan, samples_per_batch: int, max_dim: int | None, request_shots: int = 0) -> Action:
    return Action(request_shots=request_shots, samples_per_batch=samples_per_batch, num_batches=plan.k,
                  threads_per_batch=plan.p, max_dim=max_dim, mem_reserve_mb=plan.mem)
