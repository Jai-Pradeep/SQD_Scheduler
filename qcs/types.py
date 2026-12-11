"""SHARED CONTRACT between the runtime (Dev A) and the policies/models/simulator (Dev B).

Change this file only with agreement from both developers: every policy and the runtime depend on it.

Flow of one job (all decisions are made by a Policy, between solver calls):

    arrive -> READY --decide--> Action
        Action.stop                      -> job finishes; its best energy so far is its answer
        Action.request_shots > 0         -> shots go through the modeled QPU queue
        Action.cores > 0                 -> one SQD iteration runs: num_batches solves in parallel,
                                            each with threads_per_batch threads
        both of the above                -> both happen concurrently (prefetching shots while solving)
        neither (cores == 0, no shots)   -> job keeps waiting; it is offered again at the next decision point
    the job is READY again when every operation it started has finished.

A job starts with zero shots, so a policy's first action for it must request shots.
Times are seconds. Energies are total energies in Hartree (electronic + core/nuclear constant).
No field here ever contains a reference energy: references are for qcs.eval only.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

FREQ_K_MAX = 10  # string_freq_* hold n_1 .. n_10 (number of distinct strings seen exactly k times)


@dataclass(frozen=True)
class Action:
    """What a policy wants a READY job to do next."""

    stop: bool = False
    request_shots: int = 0  # new shots to request from the QPU (0 = none)
    samples_per_batch: int = 1000  # bitstrings subsampled into each batch (controls subspace size)
    num_batches: int = 0  # independent subspaces diagonalized this iteration (0 = do not solve now)
    threads_per_batch: int = 1  # cores given to each batch's solver
    max_dim: int | None = None  # cap on CI strings per spin sector (subspace dim <= max_dim**2)
    mem_reserve_mb: float = 0.0  # memory the policy expects this iteration to need, all batches together

    @property
    def cores(self) -> int:
        return self.num_batches * self.threads_per_batch if self.num_batches > 0 else 0


WAIT = Action()


@dataclass(frozen=True)
class IterationRecord:
    """Telemetry for one completed SQD iteration of one job. Measured values only."""

    job_id: str
    iteration: int  # 0-based
    t_start: float  # runtime clock when the iteration was launched
    t_end: float  # runtime clock when its last batch finished
    shots_used: int  # cumulative shots the iteration drew from
    n_unique_bitstrings: int  # distinct raw bitstrings among those shots
    n_valid_fraction: float  # fraction of shots with correct alpha/beta Hamming weights
    samples_per_batch: int
    num_batches: int
    threads_per_batch: int
    max_dim: int | None
    batch_dims: tuple[int, ...]  # subspace dimension of each batch
    batch_strings: tuple[int, ...]  # CI strings per spin sector of each batch (alpha count)
    batch_energies: tuple[float, ...]  # total energy of each batch
    energy: float  # min over batches (this iteration)
    best_energy: float  # min over all iterations so far (what the job would return if stopped now)
    batch_solve_s: tuple[float, ...]  # measured solver time of each batch (inside the worker)
    batch_peak_mem_mb: tuple[float, ...]  # measured peak memory above baseline of each batch
    prep_s: float  # measured time for recovery + subsampling (runs in the runtime process)
    classical_wall_s: float  # t_end - t_start
    core_seconds: float  # sum over batches of threads_per_batch * (batch finish - batch submit): what was ALLOCATED


@dataclass(frozen=True)
class QuantumRecord:
    """One shot request through the modeled QPU. All values are MODELED, never measured."""

    job_id: str
    shots: int
    t_submit: float
    t_start: float
    t_end: float

    @property
    def wait_s(self) -> float:
        return self.t_start - self.t_submit

    @property
    def service_s(self) -> float:
        return self.t_end - self.t_start


@dataclass(frozen=True)
class JobView:
    """What a policy may see about a job."""

    job_id: str
    problem: str
    norb: int
    nelec: tuple[int, int]
    arrival: float
    shots_available: int  # shots received so far (cumulative)
    shots_remaining_in_pool: int  # how many more shots can still be requested
    string_freq_alpha: tuple[int, ...]  # n_1..n_K over alpha strings of all received shots (raw, before recovery)
    string_freq_beta: tuple[int, ...]
    n_unique_alpha: int
    n_unique_beta: int
    history: tuple[IterationRecord, ...] = ()
    quantum: tuple[QuantumRecord, ...] = ()

    @property
    def iterations(self) -> int:
        return len(self.history)

    @property
    def best_energy(self) -> float | None:
        return self.history[-1].best_energy if self.history else None


@dataclass(frozen=True)
class RunningView:
    job_id: str
    kind: str  # "solve" or "quantum"
    cores: int
    since: float


@dataclass(frozen=True)
class ClusterView:
    now: float
    total_cores: int
    free_cores: int
    mem_budget_mb: float
    free_mem_mb: float  # budget minus memory reserved by running solves
    running: tuple[RunningView, ...] = field(default_factory=tuple)


@runtime_checkable
class Policy(Protocol):
    """A scheduling policy. Called by the runtime (live) or the simulator (replay) at decision points.

    decide() receives every READY job and must return an Action for any subset of them (missing = wait).
    The sum of Action.cores must not exceed cluster.free_cores and the sum of Action.mem_reserve_mb must
    not exceed cluster.free_mem_mb; the runtime raises PolicyError otherwise.
    """

    name: str

    def decide(self, ready: list[JobView], cluster: ClusterView) -> dict[str, Action]: ...


class PolicyError(RuntimeError):
    pass
