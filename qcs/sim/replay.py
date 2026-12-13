"""Replay simulator: the live runtime's event loop in VIRTUAL time, with modeled solves. Same Policy API.

Mirrors qcs/runtime.py decision for decision:
  * events: arrivals, QPU completions (shots become available), batch completions (cores released per batch;
    the iteration is recorded when its last batch finishes);
  * the policy is called only after something changed, for READY jobs only;
  * actions are validated exactly like the runtime (cores, memory, READY, no solve without shots, deadlock) and a
    bad action raises PolicyError;
  * recovery + subsampling (prep) runs "in the runtime process": the virtual clock advances by prep_s while an
    iteration is launched, delaying later launches in the same decision, as in the live loop;
  * the QPU is qcs.quantum.ModeledQPU itself (imported, not copied).

What is modeled instead of run (all classical times in a replay are MODELED, and the summary says so):
  * subspace sizes: qcs.sim.pool.SubspaceProxy on the job's real shot pool;
  * batch energies: a curve from qcs.sim.energy (recorded telemetry, or a synthetic curve for tests). With recorded
    telemetry, a batch whose subspace dimension is outside the recorded range of its pool has no supported energy:
    by default (uncovered = "refuse") the replay raises EnergyCoverageError; with uncovered = "flag" it runs, tags
    each iteration line with `energy_coverage` and counts the batches per job in the summary
    (`batches_below_coverage`: optimistic energies, `batches_above_coverage`: pessimistic);
  * solve time: scale_job * d^alpha * (s + (1-s)/p) * lognormal noise, alpha and s from the cost model and the
    true per-job scale from telemetry (or the cost model default times scale_factor);
  * per-batch overhead (worker/IPC; ~0.35-0.5 s per batch in the n2_sto6g fixture) and prep time;
  * peak memory: the cost model's memory formula.

Output: telemetry.jsonl and summary.json in the live format (plus "mode": "replay"), so qcs.eval works on both.
For synthetic curves, each job in the summary carries `synthetic_limit` (the curve's made-up limit), which qcs.eval
uses in place of the reference energy.
"""
from __future__ import annotations

import dataclasses
import json
import math
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from qcs.models.cost import CostModel
from qcs.quantum import ModeledQPU, QPUConfig
from qcs.sim.energy import EnergyCoverageError, RecordedCurve, SyntheticCurve, recorded_curves
from qcs.sim.pool import SimPool, SubspaceProxy, raw_stats, string_stats
from qcs.types import (Action, ClusterView, IterationRecord, JobView, Policy, PolicyError, QuantumRecord,
                       RunningView)


@dataclass
class ReplayJob:
    job_id: str
    problem: str
    pool: str
    arrival_s: float = 0.0
    seed: int = 0


@dataclass
class ReplayConfig:
    total_cores: int = 4
    mem_budget_mb: float = 4000.0
    qpu: QPUConfig = field(default_factory=QPUConfig)
    max_iterations_per_job: int = 50
    max_wall_s: float = 3600.0  # virtual seconds
    seed: int = 0
    energy: str = "synthetic"  # "synthetic" or "recorded"
    telemetry: list[str] = field(default_factory=list)  # run dirs or telemetry.jsonl files (recorded mode)
    synthetic: dict = field(default_factory=dict)  # SyntheticCurve parameters shared by all pools
    pools: dict = field(default_factory=dict)  # per-pool overrides: {pool: {"scale_factor":, "a_mha":, ...}}
    time_noise: float = 0.1  # lognormal sigma of solve times
    overhead_s: float = 0.4  # per batch, when telemetry gives none (n2_sto6g fixture: 0.35-0.5 s)
    prep_s: float = 0.1  # per iteration, when telemetry gives none
    carry_frac: float = 1.0
    cost_model: str | None = None
    uncovered: str = "refuse"  # recorded energy outside the recorded d range: "refuse" (raise) or "flag" (record)


UNCOVERED_MODES = ("refuse", "flag")


@dataclass
class _Batch:
    cores: int
    t_submit: float
    t_done: float
    solve_s: float
    mem_mb: float
    peak_mb: float
    dim: int
    strings: np.ndarray
    weights: np.ndarray
    energy: float
    done: bool = False


@dataclass
class _Solve:
    action: Action
    t_start: float
    prep_s: float
    n_shots: int
    batches: list[_Batch]
    coverage: tuple[str, ...] = ()  # per batch, recorded energy only: "below" / "in" / "above"


@dataclass
class _Job:
    spec: ReplayJob
    pool: SimPool
    proxy: SubspaceProxy
    curve: SyntheticCurve | RecordedCurve
    log_scale: float
    overhead_s: float
    prep_s: float
    rng: np.random.Generator
    status: str = "waiting"
    n_shots: int = 0
    q: QuantumRecord | None = None
    solve: _Solve | None = None
    history: list[IterationRecord] = field(default_factory=list)
    quantum: list[QuantumRecord] = field(default_factory=list)
    best: float | None = None
    t_done: float | None = None
    stop_reason: str | None = None
    n_below: int = 0  # batches below / above the recorded d range (only with uncovered = "flag")
    n_above: int = 0

    @property
    def ready(self) -> bool:
        return self.status == "active" and self.q is None and self.solve is None


class Replay:
    def __init__(self, cfg: ReplayConfig, jobs: list[ReplayJob], policy: Policy, out_dir: Path | None = None):
        ids = [j.job_id for j in jobs]
        if len(set(ids)) != len(ids):
            raise ValueError("job ids must be unique")
        if cfg.uncovered not in UNCOVERED_MODES:
            raise ValueError(f"uncovered must be one of {UNCOVERED_MODES}, got {cfg.uncovered!r}")
        self.cfg, self.policy = cfg, policy
        self.cm = CostModel.load(cfg.cost_model)
        curves = recorded_curves(cfg.telemetry, self.cm.model["time"]) if cfg.energy == "recorded" else {}
        self.jobs = {s.job_id: self._make_job(s, curves) for s in jobs}
        self.qpu = ModeledQPU(cfg.qpu)
        self.now = 0.0
        self.free_cores = cfg.total_cores
        self.out_dir = Path(out_dir) if out_dir else None
        self._lines: list[dict] = []

    def _make_job(self, s: ReplayJob, curves: dict) -> _Job:
        c = self.cfg
        over = dict(c.pools.get(s.pool, {}))
        pool = SimPool.load(s.problem, s.pool)
        rng = np.random.default_rng([c.seed, s.seed, sum(map(ord, s.job_id))])
        log_scale = self.cm.default_log_scale + math.log(over.pop("scale_factor", 1.0))
        overhead, prep = c.overhead_s, c.prep_s
        if c.energy == "recorded":
            if (s.problem, s.pool) not in curves:
                raise ValueError(f"no recorded telemetry for {s.problem}/{s.pool}")
            curve = curves[(s.problem, s.pool)]
            log_scale = curve.log_scale if curve.log_scale is not None else log_scale
            overhead = curve.overhead_s if curve.overhead_s is not None else overhead
            prep = curve.prep_s if curve.prep_s is not None else prep
        elif c.energy == "synthetic":
            curve = SyntheticCurve(**{**c.synthetic, **over})
        else:
            raise ValueError(f"unknown energy source {c.energy!r}")
        return _Job(s, pool, SubspaceProxy(pool, c.carry_frac), curve, log_scale, overhead, prep, rng)

    # ---- helpers -----------------------------------------------------------------------------------------
    def _log(self, kind: str, **payload) -> None:
        self._lines.append({"type": kind, **payload})

    def _view(self, j: _Job) -> JobView:
        fa, fb, ua, ub = string_stats(j.pool, j.n_shots)
        return JobView(job_id=j.spec.job_id, problem=j.spec.problem, norb=j.pool.norb, nelec=j.pool.nelec,
                       arrival=j.spec.arrival_s, shots_available=j.n_shots,
                       shots_remaining_in_pool=len(j.pool) - j.n_shots, string_freq_alpha=fa, string_freq_beta=fb,
                       n_unique_alpha=ua, n_unique_beta=ub, history=tuple(j.history), quantum=tuple(j.quantum))

    def _reserved_mem(self) -> float:
        return sum(b.mem_mb for j in self.jobs.values() if j.solve for b in j.solve.batches if not b.done)

    def _cluster(self) -> ClusterView:
        running = []
        for j in self.jobs.values():
            if j.solve:
                running.append(RunningView(j.spec.job_id, "solve",
                                           sum(b.cores for b in j.solve.batches if not b.done), j.solve.t_start))
            if j.q:
                running.append(RunningView(j.spec.job_id, "quantum", 0, j.q.t_submit))
        return ClusterView(now=self.now, total_cores=self.cfg.total_cores, free_cores=self.free_cores,
                           mem_budget_mb=self.cfg.mem_budget_mb,
                           free_mem_mb=self.cfg.mem_budget_mb - self._reserved_mem(), running=tuple(running))

    def _finish_job(self, j: _Job, reason: str) -> None:
        j.status, j.t_done, j.stop_reason = "done", self.now, reason
        self._log("job_done", job_id=j.spec.job_id, t=j.t_done, reason=reason, iterations=len(j.history),
                  shots=j.n_shots, best_energy=j.best)

    def _solve_seconds(self, j: _Job, dim: float, p: int) -> float:
        t = self.cm.model["time"]
        base = math.exp(j.log_scale + t["alpha"] * math.log(max(dim, 1.0)) + math.log(t["s"] + (1 - t["s"]) / p))
        return base * math.exp(j.rng.normal(0, self.cfg.time_noise))

    # ---- applying a decision (same checks as qcs.runtime.Runtime._apply) -------------------------------------
    def _apply(self, actions: dict[str, Action], cluster: ClusterView) -> bool:
        name = self.policy.name
        if not isinstance(actions, dict):
            raise PolicyError(f"{name}.decide must return a dict, got {type(actions)}")
        cores = sum(a.cores for a in actions.values())
        mem = sum(a.mem_reserve_mb for a in actions.values() if a.cores > 0)
        if cores > cluster.free_cores:
            raise PolicyError(f"{name} asked for {cores} cores, only {cluster.free_cores} free")
        if mem > cluster.free_mem_mb + 1e-9:
            raise PolicyError(f"{name} reserved {mem:.0f} MB, only {cluster.free_mem_mb:.0f} MB free")
        changed = False
        for job_id, a in actions.items():
            j = self.jobs.get(job_id)
            if j is None or not j.ready:
                raise PolicyError(f"{name} gave an action to {job_id}, which is not READY")
            if a.cores or a.request_shots or a.stop:
                self._log("decision", t=self.now, job_id=job_id, action=dataclasses.asdict(a))
            if a.stop:
                self._finish_job(j, "policy_stop")
                changed = True
                continue
            remaining = len(j.pool) - j.n_shots
            if a.request_shots > 0 and remaining > 0:
                j.q = self.qpu.submit(job_id, min(a.request_shots, remaining), self.now)
                changed = True
            if a.cores > 0:
                if j.n_shots == 0:
                    raise PolicyError(f"{name} launched an iteration of {job_id} with no shots")
                self._launch(j, a)
                changed = True
        return changed

    def _launch(self, j: _Job, a: Action) -> None:
        t_start = self.now
        prep = j.prep_s
        self.now += prep  # recovery + subsampling run in the runtime process, as in the live loop
        it = len(j.history)
        drawn = [j.proxy.batch(j.n_shots, a.samples_per_batch, a.max_dim, j.rng) for _ in range(a.num_batches)]
        dims = [len(s) ** 2 for s, _ in drawn]
        coverage = ()
        if isinstance(j.curve, RecordedCurve):
            coverage = tuple(j.curve.coverage(d) for d in dims)
            out = [(d, c) for d, c in zip(dims, coverage) if c != "in"]
            if out and self.cfg.uncovered == "refuse":
                raise EnergyCoverageError(
                    f"{j.spec.job_id} ({j.spec.pool}) iteration {it}: subspace dims {[d for d, _ in out]} are "
                    f"{sorted({c for _, c in out})} the recorded range [{j.curve.d_min:.0f}, {j.curve.d_max:.0f}]; "
                    "the recorded curve has no energy there (below = optimistic, above = pessimistic)")
            j.n_below += sum(c == "below" for c in coverage)
            j.n_above += sum(c == "above" for c in coverage)
        energies = j.curve.batch_energies(dims, it, j.rng)
        share = a.mem_reserve_mb / max(1, a.num_batches)
        batches = []
        for (s, w), d, e in zip(drawn, dims, energies):
            solve = self._solve_seconds(j, d, a.threads_per_batch)
            peak = self.cm.predict_memory_mb(len(s), a.threads_per_batch)
            batches.append(_Batch(a.threads_per_batch, self.now, self.now + solve + j.overhead_s, solve, share,
                                  peak, d, s, w, e))
        self.free_cores -= a.cores
        j.solve = _Solve(a, t_start, prep, j.n_shots, batches, coverage)

    def _collect(self, j: _Job) -> bool:
        s = j.solve
        progressed = False
        for b in s.batches:
            if not b.done and b.t_done <= self.now:
                b.done = True
                self.free_cores += b.cores
                progressed = True
        if all(b.done for b in s.batches):
            i = int(np.argmin([b.energy for b in s.batches]))
            j.proxy.choose(s.batches[i].strings, s.batches[i].weights)
            e = s.batches[i].energy
            j.best = e if j.best is None else min(j.best, e)
            t_end = max(b.t_done for b in s.batches)
            n_raw, valid = raw_stats(j.pool, s.n_shots)
            rec = IterationRecord(
                job_id=j.spec.job_id, iteration=len(j.history), t_start=s.t_start, t_end=t_end,
                shots_used=s.n_shots, n_unique_bitstrings=n_raw, n_valid_fraction=valid,
                samples_per_batch=s.action.samples_per_batch, num_batches=s.action.num_batches,
                threads_per_batch=s.action.threads_per_batch, max_dim=s.action.max_dim,
                batch_dims=tuple(b.dim for b in s.batches), batch_strings=tuple(len(b.strings) for b in s.batches),
                batch_energies=tuple(b.energy for b in s.batches), energy=e, best_energy=j.best,
                batch_solve_s=tuple(b.solve_s for b in s.batches),
                batch_peak_mem_mb=tuple(b.peak_mb for b in s.batches), prep_s=s.prep_s,
                classical_wall_s=t_end - s.t_start,
                core_seconds=sum(b.cores * (b.t_done - b.t_submit) for b in s.batches))
            j.history.append(rec)
            j.solve = None
            extra = {"energy_coverage": list(s.coverage)} if s.coverage else {}
            self._log("iteration", **dataclasses.asdict(rec), **extra)
        return progressed

    # ---- main loop ---------------------------------------------------------------------------------------------
    def run(self) -> dict:
        self._log("run", policy=self.policy.name, mode="replay", config=_jsonable(dataclasses.asdict(self.cfg)),
                  jobs=[dataclasses.asdict(j.spec) for j in self.jobs.values()], host="replay")
        dirty = True
        while True:
            if self.now > self.cfg.max_wall_s:
                for j in self.jobs.values():
                    if j.status != "done":
                        self._finish_job(j, "timeout")
                break
            for j in self.jobs.values():
                if j.status == "waiting" and j.spec.arrival_s <= self.now:
                    j.status, dirty = "active", True
                    self._log("arrival", t=self.now, job_id=j.spec.job_id)
                if j.q is not None and j.q.t_end <= self.now:
                    j.n_shots += j.q.shots
                    j.quantum.append(j.q)
                    self._log("quantum", **dataclasses.asdict(j.q), wait_s=j.q.wait_s, service_s=j.q.service_s)
                    j.q, dirty = None, True
                if j.solve is not None and self._collect(j):
                    dirty = True
            for j in self.jobs.values():
                if j.ready and len(j.history) >= self.cfg.max_iterations_per_job:
                    self._finish_job(j, "max_iterations")
            if all(j.status == "done" for j in self.jobs.values()):
                break
            ready = [j for j in self.jobs.values() if j.ready]
            if dirty and ready:
                cluster = self._cluster()
                actions = self.policy.decide([self._view(j) for j in ready], cluster)
                started = self._apply(actions, cluster)
                busy = any(j.q or j.solve for j in self.jobs.values())
                pending = any(j.status == "waiting" for j in self.jobs.values())
                if not started and not busy and not pending and any(j.ready for j in self.jobs.values()):
                    raise PolicyError(f"{self.policy.name} left every job waiting with nothing running (deadlock)")
            dirty = False
            nxt = [j.q.t_end for j in self.jobs.values() if j.q] + \
                  [j.spec.arrival_s for j in self.jobs.values() if j.status == "waiting"] + \
                  [b.t_done for j in self.jobs.values() if j.solve for b in j.solve.batches if not b.done]
            if nxt:
                self.now = max(self.now, min(nxt))
            else:
                # Nothing in flight, but jobs remain (e.g. the policy stopped one job and gave the others nothing).
                # The live loop would idle until max_wall_s; here the policy is asked again, and the deadlock check
                # above raises if it still does nothing.
                dirty = True
        summary = self.summary()
        if self.out_dir:
            self.out_dir.mkdir(parents=True, exist_ok=True)
            with open(self.out_dir / "telemetry.jsonl", "w") as fh:
                for x in self._lines:
                    fh.write(json.dumps(x, default=_jsonable) + "\n")
            (self.out_dir / "summary.json").write_text(json.dumps(summary, indent=1, default=_jsonable))
        return summary

    def telemetry(self) -> list[dict]:
        return list(self._lines)

    def summary(self) -> dict:
        jobs = []
        for j in self.jobs.values():
            mems = [m for r in j.history for m in r.batch_peak_mem_mb]
            row = dict(
                job_id=j.spec.job_id, problem=j.spec.problem, pool=j.spec.pool, arrival_s=j.spec.arrival_s,
                t_done=j.t_done, jct_s=None if j.t_done is None else j.t_done - j.spec.arrival_s,
                stop_reason=j.stop_reason, iterations=len(j.history), shots=j.n_shots, best_energy=j.best,
                core_seconds=sum(r.core_seconds for r in j.history),
                solve_seconds=sum(sum(r.batch_solve_s) for r in j.history),
                prep_seconds=sum(r.prep_s for r in j.history),
                qpu_service_s=sum(q.service_s for q in j.quantum), qpu_wait_s=sum(q.wait_s for q in j.quantum),
                peak_mem_mb=max(mems) if mems else 0.0)
            if isinstance(j.curve, SyntheticCurve):
                row["synthetic_limit"] = j.curve.e_limit
            else:
                row.update(recorded_d_range=[j.curve.d_min, j.curve.d_max],
                           batches_below_coverage=j.n_below, batches_above_coverage=j.n_above)
            jobs.append(row)
        done = [x["t_done"] for x in jobs if x["t_done"] is not None]
        extra = {"uncovered": self.cfg.uncovered} if self.cfg.energy == "recorded" else {}
        return dict(policy=self.policy.name, mode="replay", energy_source=self.cfg.energy,
                    classical_times="MODELED (replay)", quantum_times="MODELED", seed=self.cfg.seed,
                    total_cores=self.cfg.total_cores, mem_budget_mb=self.cfg.mem_budget_mb,
                    makespan_s=max(done) if done else None, jobs=jobs, **extra)


def _jsonable(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if dataclasses.is_dataclass(o):
        return dataclasses.asdict(o)
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    return o


# ---- building a replay from the same TOML configs the live runtime uses ------------------------------------------

def load_config(path: str | Path, **overrides) -> tuple[ReplayConfig, list[ReplayJob], dict]:
    """(ReplayConfig, jobs, raw toml). [runtime], [qpu], [[jobs]] as in configs/*.toml; optional [replay] section."""
    raw = tomllib.loads(Path(path).read_text())
    rt = {k: v for k, v in raw.get("runtime", {}).items() if k in {f.name for f in dataclasses.fields(ReplayConfig)}}
    rep = dict(raw.get("replay", {}))
    cfg = ReplayConfig(qpu=QPUConfig(**raw.get("qpu", {})), **rt, **rep)
    for k, v in overrides.items():
        setattr(cfg, k, v)
    problem = raw["problem"]
    jobs = [ReplayJob(problem=j.get("problem", problem), **{k: v for k, v in j.items() if k != "problem"})
            for j in raw["jobs"]]
    return cfg, jobs, raw


def run_alone(cfg: ReplayConfig, jobs: list[ReplayJob], make_policy: Callable[[], Policy]) -> dict[str, float]:
    """JCT of each job when it runs ALONE on the same cluster (arrival moved to 0), for slowdown = shared / alone."""
    out = {}
    for s in jobs:
        alone = dataclasses.replace(s, arrival_s=0.0)
        summ = Replay(cfg, [alone], make_policy()).run()
        out[s.job_id] = summ["jobs"][0]["jct_s"]
    return out
