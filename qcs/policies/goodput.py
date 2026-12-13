"""goodput (OUR policy): novelty-driven shots, convergence-based stopping, greedy marginal-utility core allocation.

At every decision point, for each READY job:

1. First shots. A job with no shots requests `initial_shots`.
2. Stop? (qcs.models.convergence.StopRule) when the predicted remaining gain stays below eps_mha for `patience`
   iterations, or when sampling is saturated (missing mass < tau, or no shots left to request) and the last gain
   was below eps_mha, or after max_iterations.
3. More shots? (qcs.models.novelty) request m = shot_growth * shots_so_far (so t = m/n <= 1 and Good-Toulmin is
   reliable) only if the missing mass is >= tau AND Good-Toulmin predicts >= min_new_strings new alpha+beta
   strings AND the job is not predicted to be nearly converged. Shots arrive while the job solves (prefetch), and
   the next iteration uses them.
4. Cores. Every solve-ready job is a candidate. The value of one iteration with K batches is
       G(K) = next_gain + sigma * (c(K) - c(K_last))    mHa       (convergence + batches models)
   where next_gain = r * g_t (or g_prior_mha before two iterations exist) and sigma is the pooled batch spread.
   The job's progress rate is rate(K, p) = G(K) / T(p), with T(p) the predicted wall time of one iteration with
   p threads per batch (cost model, scale learned from the job's own solves, plus last prep time).
   a. Base: in order of rate per core, each candidate gets K0 batches of 1 thread (K0 = first_batches on the
      first iteration so the batch spread can be measured, else 1) while cores and memory last.
   b. Greedy: repeatedly apply the single best option among all jobs, "+1 batch" (costs p cores) or "+1 thread"
      (costs K cores), by marginal rate per extra core (mHa per second per core, i.e. predicted mHa per
      core-second). An option is taken only if its marginal rate is >= min_marginal_frac times the job's current
      average rate per core: an extra core must be at least half as productive as the cores the job already has.
      Without this guard spare cores would go to near-useless threads and inflate allocated core-seconds.
   Greedy is optimal for concave utilities; both axes have diminishing returns (Amdahl, c(K)).
5. Memory: each plan reserves K * predicted peak per batch * mem_safety and must fit in free memory.

Liveness: if nothing is running and no plan fits in memory, the best job still gets 1 core with its reservation
clipped to the free memory (otherwise the runtime would deadlock). Memory is not binding at laptop scale.

Every threshold below is a parameter; tune them only on the TUNING split.

Ablation switches (batch 3). Each removes ONE component and defaults to the full policy:
  use_novelty=False      shots follow `fixed`'s schedule: before iteration t the job has initial_shots +
                         shots_per_iteration * t shots; missing shots are requested and the job waits for them, as
                         in `fixed` (no Good-Toulmin / missing-mass decision about shots).
  use_batch_value=False  from iteration 1 on, K stays 1: only threads grow. On the FIRST iteration nothing changes:
                         K starts at first_batches and may still grow by the batch-value rule, exactly as in the
                         full policy (so the switch removes batch value after iteration 0 only).
  use_stop_rule=False    no convergence/saturation stop: the job stops at max_iterations (set it to tuned fixed's
                         iteration count for the ablation).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from qcs.models.batches import c_k, recent_sigma
from qcs.models.convergence import StopRule, gains_mha, next_gain, remaining_gain
from qcs.models.cost import CostModel
from qcs.models.novelty import job_missing_mass, job_new_strings
from qcs.policies._common import JobCostView, Plan, cost_view, mem_reserve, nothing_running, solve_action
from qcs.types import Action, ClusterView, JobView


@dataclass
class GoodputPolicy:
    # --- shots (novelty) ---
    initial_shots: int = 20_000  # same as the `fixed` baseline, so differences come from adapting, not from start
    shot_growth: float = 0.5  # request m = shot_growth * current shots; must be <= 1 (Good-Toulmin range)
    min_new_strings: float = 10.0  # request only if >= this many new alpha+beta strings are expected
    max_shots: int | None = None  # optional per-job shot budget
    # --- subspace (not adapted yet) ---
    samples_per_batch: int = 1000
    max_dim: int | None = None
    # --- stopping ---
    eps_mha: float = 0.5  # negligible gain: a third of chemical accuracy (1.6 mHa)
    patience: int = 2
    tau_missing_mass: float = 0.002  # per-shot new-string probability below which sampling counts as saturated
    max_iterations: int = 12  # safety cap
    # --- value prediction ---
    r_prior: float = 0.5  # gain ratio assumed before two gains are known
    g_prior_mha: float = 10.0  # gain assumed for iterations 1 and 2 (16.5 mHa error after 1 iteration measured)
    sigma_prior_mha: float = 1.0  # batch spread assumed before any K >= 2 iteration
    min_gain_mha: float = 1e-3  # floor on predicted gain so rates stay positive and comparable
    # --- allocation ---
    first_batches: int = 2
    max_batches: int = 8
    max_threads: int = 4  # Amdahl with s ~ 0.24: 4 -> 8 threads gains little
    min_marginal_frac: float = 0.5
    mem_safety: float = 1.5
    cost_model: str | None = None  # path to a cost_model.json (default data/cost_model.json)
    # --- ablation switches (all True = the full policy) ---
    use_novelty: bool = True
    use_batch_value: bool = True
    use_stop_rule: bool = True
    shots_per_iteration: int = 0  # shot schedule used only when use_novelty=False (same meaning as in `fixed`)
    name: str = "goodput"
    _cm: CostModel = field(init=False, repr=False)
    _stop: StopRule = field(init=False, repr=False)

    def __post_init__(self):
        if not 0 < self.shot_growth <= 1:
            raise ValueError("shot_growth must be in (0, 1]: Good-Toulmin is unreliable beyond doubling")
        self._cm = CostModel.load(self.cost_model)
        self._stop = StopRule(eps_mha=self.eps_mha, patience=self.patience, tau=self.tau_missing_mass)

    # ---- per-job rules -----------------------------------------------------------------------------------
    def _shot_budget(self, job: JobView) -> int:
        left = job.shots_remaining_in_pool
        if self.max_shots is not None:
            left = min(left, self.max_shots - job.shots_available)
        return max(0, left)

    def stop_reason(self, job: JobView) -> str | None:
        if job.iterations >= self.max_iterations:
            return "max_iterations"
        if not job.history or not self.use_stop_rule:
            return None
        mm = job_missing_mass(job) if self._shot_budget(job) > 0 else 0.0
        return self._stop.check([r.best_energy for r in job.history], mm)

    def scheduled_shots_missing(self, job: JobView) -> int:
        """use_novelty=False: shots still missing before the next iteration under `fixed`'s schedule."""
        target = self.initial_shots + self.shots_per_iteration * job.iterations
        return min(self._shot_budget(job), max(0, target - job.shots_available))

    def shots_to_request(self, job: JobView) -> int:
        if not self.use_novelty:
            return 0  # the schedule is handled in decide(): the job waits for its scheduled shots
        budget = self._shot_budget(job)
        if budget <= 0 or job_missing_mass(job) < self.tau_missing_mass:
            return 0
        rem = remaining_gain(gains_mha([r.best_energy for r in job.history]))
        if rem is not None and rem < self.eps_mha:
            return 0  # nearly converged: shots would arrive after the job stops
        m = min(budget, max(1, int(self.shot_growth * job.shots_available)))
        return m if job_new_strings(job, m) >= self.min_new_strings else 0

    def iteration_value(self, job: JobView, k: int) -> float:
        """Predicted lowering of the best energy (mHa) from one more iteration with k batches."""
        s = recent_sigma(job.history)
        sigma = s * 1e3 if s is not None else self.sigma_prior_mha
        g = gains_mha([r.best_energy for r in job.history])
        nxt = next_gain(g, self.r_prior)
        if nxt is None:  # fewer than two iterations: optimistic prior
            return self.g_prior_mha + sigma * c_k(k)
        k_last = job.history[-1].num_batches
        return max(self.min_gain_mha, nxt + sigma * (c_k(k) - c_k(k_last)))

    # ---- allocation ----------------------------------------------------------------------------------------
    def _rate(self, v: JobCostView, k: int, p: int) -> float:
        return self.iteration_value(v.job, k) / v.seconds(p)

    def allocate(self, jobs: list[JobView], cluster: ClusterView) -> dict[str, Plan]:
        free_c, free_m = cluster.free_cores, cluster.free_mem_mb
        views = [cost_view(self._cm, j, self.max_dim) for j in jobs]
        plans: dict[str, Plan] = {}

        def k0(v):
            return min(self.first_batches, self.max_batches) if v.job.iterations == 0 else 1

        order = sorted(views, key=lambda v: (-self._rate(v, k0(v), 1) / k0(v), v.job.arrival, v.job.job_id))
        for v in order:  # a. base allocation
            for k in dict.fromkeys((k0(v), 1)):
                mem = mem_reserve(self._cm, v.strings, k, 1, self.mem_safety)
                if k <= free_c and mem <= free_m:
                    plans[v.job.job_id] = Plan(v, k, 1, mem)
                    free_c, free_m = free_c - k, free_m - mem
                    break
        if not plans and order and free_c >= 1 and free_m > 0 and nothing_running(cluster):  # liveness
            v = order[0]
            mem = min(mem_reserve(self._cm, v.strings, 1, 1, self.mem_safety), free_m)
            plans[v.job.job_id] = Plan(v, 1, 1, mem)
            free_c, free_m = free_c - 1, free_m - mem

        while True:  # b. greedy growth
            best = None
            for jid, pl in plans.items():
                cur = self._rate(pl.view, pl.k, pl.p)
                more_k = pl.k < self.max_batches and (self.use_batch_value or pl.view.job.iterations == 0)
                opts = ([(pl.k + 1, pl.p)] if more_k else []) + \
                       ([(pl.k, pl.p + 1)] if pl.p < self.max_threads else [])
                for k, p in opts:
                    dc = k * p - pl.cores
                    mem = mem_reserve(self._cm, pl.view.strings, k, p, self.mem_safety)
                    if dc > free_c or mem - pl.mem > free_m:
                        continue
                    mu = (self._rate(pl.view, k, p) - cur) / dc
                    if mu < self.min_marginal_frac * cur / pl.cores:
                        continue
                    if best is None or mu > best[0]:
                        best = (mu, jid, k, p, mem)
            if best is None:
                return plans
            _, jid, k, p, mem = best
            pl = plans[jid]
            free_c -= k * p - pl.cores
            free_m -= mem - pl.mem
            plans[jid] = Plan(pl.view, k, p, mem)

    # ---- the Policy API --------------------------------------------------------------------------------------
    def decide(self, ready: list[JobView], cluster: ClusterView) -> dict[str, Action]:
        actions: dict[str, Action] = {}
        solvable: list[tuple[JobView, int]] = []
        for job in sorted(ready, key=lambda j: (j.arrival, j.job_id)):
            if job.shots_available == 0:
                budget = self._shot_budget(job)
                actions[job.job_id] = (Action(request_shots=min(self.initial_shots, budget)) if budget > 0
                                       else Action(stop=True))
                continue
            if self.stop_reason(job):
                actions[job.job_id] = Action(stop=True)
                continue
            if not self.use_novelty and (missing := self.scheduled_shots_missing(job)) > 0:
                actions[job.job_id] = Action(request_shots=missing)
                continue
            solvable.append((job, self.shots_to_request(job)))
        plans = self.allocate([j for j, _ in solvable], cluster)
        for job, shots in solvable:
            plan = plans.get(job.job_id)
            if plan is not None:
                actions[job.job_id] = solve_action(plan, self.samples_per_batch, self.max_dim, shots)
            elif shots > 0:
                actions[job.job_id] = Action(request_shots=shots)
        return actions


POLICY = GoodputPolicy
