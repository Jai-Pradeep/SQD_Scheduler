"""Live runtime: runs several SQD jobs concurrently under a Policy, on real cores, with a modeled QPU.

Event loop (single thread in this process):
  arrivals -> QPU completions (shots become available) -> finished batches (release cores; when an iteration's
  last batch finishes, absorb results and record telemetry) -> if anything changed, ask the policy for actions
  for every READY job -> apply them (QPU requests, iteration launches, stops) -> wait for the next event.

Classical times are MEASURED (wall clock, real contention). Quantum times are MODELED (qcs.quantum) and kept in
separate QuantumRecords. Nothing here reads reference energies.
"""
from __future__ import annotations

import dataclasses
import json
import platform
import time
from concurrent.futures import FIRST_COMPLETED
from concurrent.futures import wait as wait_futures
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from qcs.executor import Executor
from qcs.quantum import ModeledQPU, QPUConfig
from qcs.sampling import load_pool
from qcs.sqd_step import BatchResult, Prepared, SQDJob
from qcs.types import (Action, ClusterView, IterationRecord, JobView, Policy, PolicyError, QuantumRecord,
                       RunningView)
from qcs.worker import SolveTask


@dataclass
class JobSpec:
    job_id: str
    problem: str
    pool: str  # pool name inside data/<problem>/pools/, e.g. N2_1.00
    arrival_s: float = 0.0
    seed: int = 0


@dataclass
class RuntimeConfig:
    total_cores: int = 4
    mem_budget_mb: float = 4000.0
    qpu: QPUConfig = field(default_factory=QPUConfig)
    max_iterations_per_job: int = 50
    max_wall_s: float = 3600.0
    symmetrize_spin: bool = True
    carryover_threshold: float = 1e-4


@dataclass
class _Batch:
    future: object
    cpus: tuple[int, ...]
    t_submit: float
    mem_mb: float
    t_done: float | None = None


@dataclass
class _Solve:
    prepared: Prepared
    action: Action
    t_start: float
    batches: list[_Batch]


@dataclass
class _Job:
    spec: JobSpec
    sqd: SQDJob
    status: str = "waiting"  # waiting -> active -> done
    q: QuantumRecord | None = None
    solve: _Solve | None = None
    history: list[IterationRecord] = field(default_factory=list)
    quantum: list[QuantumRecord] = field(default_factory=list)
    t_done: float | None = None
    stop_reason: str | None = None
    _stats: tuple | None = None

    @property
    def ready(self) -> bool:
        return self.status == "active" and self.q is None and self.solve is None


def _jsonable(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if dataclasses.is_dataclass(o):
        return dataclasses.asdict(o)
    raise TypeError(type(o))


class Runtime:
    def __init__(self, cfg: RuntimeConfig, jobs: list[JobSpec], policy: Policy, out_dir: Path | None = None,
                 verbose: bool = True):
        self.cfg, self.policy, self.verbose = cfg, policy, verbose
        ids = [j.job_id for j in jobs]
        if len(set(ids)) != len(ids):
            raise ValueError("job ids must be unique")
        self.jobs = {
            s.job_id: _Job(s, SQDJob(s.job_id, load_pool(s.problem, s.pool), seed=s.seed,
                                     symmetrize_spin=cfg.symmetrize_spin))
            for s in jobs
        }
        self.qpu = ModeledQPU(cfg.qpu)
        self.out_dir = Path(out_dir) if out_dir else None
        self._log_fh = None
        self._t0 = time.perf_counter()  # reset when the run starts (after worker warmup)

    # ---- helpers ---------------------------------------------------------------------------
    def now(self) -> float:
        return time.perf_counter() - self._t0

    def _log(self, kind: str, **payload) -> None:
        if self._log_fh:
            self._log_fh.write(json.dumps({"type": kind, **payload}, default=_jsonable) + "\n")
            self._log_fh.flush()

    def _say(self, msg: str) -> None:
        if self.verbose:
            print(f"[{self.now():7.1f}s] {msg}", flush=True)

    def _view(self, j: _Job) -> JobView:
        if j._stats is None or j._stats[0] != j.sqd.n_shots:
            j._stats = (j.sqd.n_shots, *j.sqd.string_stats())
        _, fa, fb, ua, ub = j._stats
        return JobView(
            job_id=j.spec.job_id, problem=j.spec.problem, norb=j.sqd.norb, nelec=j.sqd.nelec,
            arrival=j.spec.arrival_s, shots_available=j.sqd.n_shots, shots_remaining_in_pool=j.sqd.shots_remaining,
            string_freq_alpha=fa, string_freq_beta=fb, n_unique_alpha=ua, n_unique_beta=ub,
            history=tuple(j.history), quantum=tuple(j.quantum),
        )

    def _reserved_mem(self) -> float:
        return sum(b.mem_mb for j in self.jobs.values() if j.solve for b in j.solve.batches if b.t_done is None)

    def _cluster(self) -> ClusterView:
        running = []
        for j in self.jobs.values():
            if j.solve:
                live = [b for b in j.solve.batches if b.t_done is None]
                running.append(RunningView(j.spec.job_id, "solve", sum(len(b.cpus) for b in live), j.solve.t_start))
            if j.q:
                running.append(RunningView(j.spec.job_id, "quantum", 0, j.q.t_submit))
        return ClusterView(now=self.now(), total_cores=self.cfg.total_cores, free_cores=self.executor.slots.free,
                           mem_budget_mb=self.cfg.mem_budget_mb,
                           free_mem_mb=self.cfg.mem_budget_mb - self._reserved_mem(), running=tuple(running))

    def _finish_job(self, j: _Job, reason: str) -> None:
        j.status, j.t_done, j.stop_reason = "done", self.now(), reason
        self._log("job_done", job_id=j.spec.job_id, t=j.t_done, reason=reason, iterations=len(j.history),
                  shots=j.sqd.n_shots, best_energy=j.sqd.best_energy)
        self._say(f"{j.spec.job_id} done ({reason}) after {len(j.history)} iterations, E={j.sqd.best_energy}")

    # ---- applying a decision -------------------------------------------------------------------
    def _apply(self, actions: dict[str, Action], cluster: ClusterView) -> bool:
        """Validate and apply. Returns True if anything was started or stopped."""
        if not isinstance(actions, dict):
            raise PolicyError(f"{self.policy.name}.decide must return a dict, got {type(actions)}")
        cores = sum(a.cores for a in actions.values())
        mem = sum(a.mem_reserve_mb for a in actions.values() if a.cores > 0)
        if cores > cluster.free_cores:
            raise PolicyError(f"{self.policy.name} asked for {cores} cores, only {cluster.free_cores} free")
        if mem > cluster.free_mem_mb + 1e-9:
            raise PolicyError(f"{self.policy.name} reserved {mem:.0f} MB, only {cluster.free_mem_mb:.0f} MB free")
        changed = False
        for job_id, a in actions.items():
            j = self.jobs.get(job_id)
            if j is None or not j.ready:
                raise PolicyError(f"{self.policy.name} gave an action to {job_id}, which is not READY")
            if a.cores or a.request_shots or a.stop:
                self._log("decision", t=self.now(), job_id=job_id, action=dataclasses.asdict(a))
            if a.stop:
                self._finish_job(j, "policy_stop")
                changed = True
                continue
            if a.request_shots > 0 and j.sqd.shots_remaining > 0:
                n = min(a.request_shots, j.sqd.shots_remaining)
                j.q = self.qpu.submit(job_id, n, self.now())
                changed = True
            if a.cores > 0:
                if j.sqd.n_shots == 0:
                    raise PolicyError(f"{self.policy.name} launched an iteration of {job_id} with no shots")
                t_start = self.now()
                prep = j.sqd.prepare(a.samples_per_batch, a.num_batches, a.max_dim)
                batches = []
                share = a.mem_reserve_mb / max(1, len(prep.subspaces))
                for i, (sa, sb) in enumerate(prep.subspaces):
                    cpus = self.executor.slots.allocate(a.threads_per_batch)
                    task = SolveTask(job_id, prep.iteration, i, sa, sb, j.sqd.pool.hcore, j.sqd.pool.eri,
                                     j.sqd.norb, j.sqd.nelec, threads=a.threads_per_batch, cpus=cpus,
                                     symmetrize_spin=self.cfg.symmetrize_spin,
                                     carryover_threshold=self.cfg.carryover_threshold)
                    batches.append(_Batch(self.executor.submit(task), cpus, self.now(), share))
                j.solve = _Solve(prep, a, t_start, batches)
                self._say(f"{job_id} it{prep.iteration} start: K={a.num_batches} p={a.threads_per_batch} "
                          f"b={a.samples_per_batch} max_dim={a.max_dim} dims={[len(s[0]) ** 2 for s in prep.subspaces]} "
                          f"prep={prep.prep_s:.2f}s")
                changed = True
        return changed

    def _collect(self, j: _Job) -> bool:
        s = j.solve
        progressed = False
        for b in s.batches:
            if b.t_done is None and b.future.done():
                b.future.result()  # re-raise worker errors immediately
                b.t_done = self.now()
                self.executor.slots.release(b.cpus)
                progressed = True
        if all(b.t_done is not None for b in s.batches):
            outs = [b.future.result() for b in s.batches]
            idx, e = j.sqd.finish([BatchResult(o.energy, o.occupancies, o.carryover) for o in outs])
            t_end = max(b.t_done for b in s.batches)
            ec = j.sqd.pool.ecore
            rec = IterationRecord(
                job_id=j.spec.job_id, iteration=s.prepared.iteration, t_start=s.t_start, t_end=t_end,
                shots_used=s.prepared.shots_used, n_unique_bitstrings=s.prepared.n_unique_bitstrings,
                n_valid_fraction=s.prepared.valid_fraction, samples_per_batch=s.action.samples_per_batch,
                num_batches=s.action.num_batches, threads_per_batch=s.action.threads_per_batch,
                max_dim=s.action.max_dim, batch_dims=tuple(o.dim for o in outs),
                batch_strings=tuple(o.n_strings for o in outs), batch_energies=tuple(o.energy + ec for o in outs),
                energy=e, best_energy=j.sqd.best_energy, batch_solve_s=tuple(o.solve_s for o in outs),
                batch_peak_mem_mb=tuple(o.peak_mem_mb for o in outs), prep_s=s.prepared.prep_s,
                classical_wall_s=t_end - s.t_start,
                core_seconds=sum(len(b.cpus) * (b.t_done - b.t_submit) for b in s.batches),
            )
            j.history.append(rec)
            j.solve = None
            self._log("iteration", **dataclasses.asdict(rec))
            self._say(f"{j.spec.job_id} it{rec.iteration} done: E={e:.6f} best={rec.best_energy:.6f} "
                      f"dims={list(rec.batch_dims)} solve={[round(x, 2) for x in rec.batch_solve_s]}s "
                      f"mem={[round(x) for x in rec.batch_peak_mem_mb]}MB wall={rec.classical_wall_s:.2f}s")
        return progressed

    # ---- main loop -------------------------------------------------------------------------
    def run(self) -> dict:
        self.executor = Executor(self.cfg.total_cores)
        try:
            self._say("starting workers")
            self.executor.warmup()
            if self.out_dir:
                self.out_dir.mkdir(parents=True, exist_ok=True)
                self._log_fh = open(self.out_dir / "telemetry.jsonl", "w")
            self._t0 = time.perf_counter()
            self._log("run", policy=self.policy.name, config=dataclasses.asdict(self.cfg),
                      jobs=[dataclasses.asdict(j.spec) for j in self.jobs.values()], host=platform.node())
            self._loop()
        finally:
            self.executor.shutdown()
            if self._log_fh:
                self._log_fh.close()
        summary = self.summary()
        if self.out_dir:
            (self.out_dir / "summary.json").write_text(json.dumps(summary, indent=1, default=_jsonable))
        return summary

    def _loop(self) -> None:
        dirty = True
        while True:
            now = self.now()
            if now > self.cfg.max_wall_s:
                for j in self.jobs.values():
                    if j.status != "done":
                        self._finish_job(j, "timeout")
                break
            for j in self.jobs.values():
                if j.status == "waiting" and j.spec.arrival_s <= now:
                    j.status, dirty = "active", True
                    self._log("arrival", t=now, job_id=j.spec.job_id)
                if j.q is not None and j.q.t_end <= now:
                    j.sqd.add_shots(j.q.shots)
                    j.quantum.append(j.q)
                    self._log("quantum", **dataclasses.asdict(j.q), wait_s=j.q.wait_s, service_s=j.q.service_s)
                    self._say(f"{j.spec.job_id} got {j.q.shots} shots (modeled wait {j.q.wait_s:.1f}s, "
                              f"service {j.q.service_s:.1f}s); total {j.sqd.n_shots}")
                    j.q, dirty = None, True
                if j.solve is not None and self._collect(j):
                    dirty = True
            for j in self.jobs.values():
                if j.ready and j.sqd.iteration >= self.cfg.max_iterations_per_job:
                    self._finish_job(j, "max_iterations")
            if all(j.status == "done" for j in self.jobs.values()):
                break
            ready = [j for j in self.jobs.values() if j.ready]
            if dirty and ready:
                cluster = self._cluster()
                actions = self.policy.decide([self._view(j) for j in ready], cluster)
                started = self._apply(actions, cluster)
                busy = any(j.q or j.solve for j in self.jobs.values())
                pending_arrivals = any(j.status == "waiting" for j in self.jobs.values())
                if not started and not busy and not pending_arrivals and any(j.ready for j in self.jobs.values()):
                    raise PolicyError(f"{self.policy.name} left every job waiting with nothing running (deadlock)")
            dirty = False
            # wait for the next event
            nxt = [j.q.t_end for j in self.jobs.values() if j.q] + \
                  [j.spec.arrival_s for j in self.jobs.values() if j.status == "waiting"]
            timeout = min([0.25] + [max(0.0, t - self.now()) for t in nxt])
            futures = [b.future for j in self.jobs.values() if j.solve for b in j.solve.batches if b.t_done is None]
            if futures:
                wait_futures(futures, timeout=timeout, return_when=FIRST_COMPLETED)
            else:
                time.sleep(timeout)

    def summary(self) -> dict:
        jobs = []
        for j in self.jobs.values():
            mems = [m for r in j.history for m in r.batch_peak_mem_mb]
            jobs.append(dict(
                job_id=j.spec.job_id, problem=j.spec.problem, pool=j.spec.pool, arrival_s=j.spec.arrival_s,
                t_done=j.t_done, jct_s=None if j.t_done is None else j.t_done - j.spec.arrival_s,
                stop_reason=j.stop_reason, iterations=len(j.history), shots=j.sqd.n_shots,
                best_energy=j.sqd.best_energy, core_seconds=sum(r.core_seconds for r in j.history),
                solve_seconds=sum(sum(r.batch_solve_s) for r in j.history),
                prep_seconds=sum(r.prep_s for r in j.history),
                qpu_service_s=sum(q.service_s for q in j.quantum), qpu_wait_s=sum(q.wait_s for q in j.quantum),
                peak_mem_mb=max(mems) if mems else 0.0,
            ))
        done = [x["t_done"] for x in jobs if x["t_done"] is not None]
        return dict(policy=self.policy.name, total_cores=self.cfg.total_cores,
                    mem_budget_mb=self.cfg.mem_budget_mb, makespan_s=max(done) if done else None, jobs=jobs)
