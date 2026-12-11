"""Solver worker: runs ONE batch diagonalization inside a persistent worker process.

Per task it pins the process to the given CPUs, limits OpenMP/BLAS threads, resets the peak-RSS counter
(write "5" to /proc/self/clear_refs, Linux >= 4.0; verified on WSL2), solves with qiskit-addon-sqd's solve_sci
(PySCF selected-CI in a fixed subspace), and reports energy, occupancies, carryover strings, solve time and
peak memory above the pre-solve RSS. The tutorial's solver settings are the defaults (spin_sq=0, max_cycle=200).
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass

import numpy as np


@dataclass
class SolveTask:
    job_id: str
    iteration: int
    batch: int
    strs_a: np.ndarray
    strs_b: np.ndarray
    hcore: np.ndarray
    eri: np.ndarray
    norb: int
    nelec: tuple[int, int]
    threads: int
    cpus: tuple[int, ...]
    symmetrize_spin: bool = True
    carryover_threshold: float = 1e-4
    spin_sq: float | None = 0.0
    max_cycle: int = 200


@dataclass
class SolveOut:
    job_id: str
    iteration: int
    batch: int
    energy: float  # electronic, without ecore
    occupancies: tuple[np.ndarray, np.ndarray]
    carryover: tuple[np.ndarray, np.ndarray]
    dim: int
    n_strings: int
    solve_s: float
    peak_mem_mb: float
    pid: int


def _status_kb(field: str) -> int | None:
    try:
        with open("/proc/self/status") as fh:
            for line in fh:
                if line.startswith(field):
                    return int(line.split()[1])
    except OSError:
        return None
    return None


def _reset_peak() -> bool:
    try:
        with open("/proc/self/clear_refs", "w") as fh:
            fh.write("5")
        return True
    except OSError:
        return False


def init_worker() -> None:
    """Import heavy modules once per worker so that solve time excludes import time."""
    import pyscf.fci.selected_ci  # noqa: F401
    import qiskit_addon_sqd.fermion  # noqa: F401
    import threadpoolctl  # noqa: F401


def warmup(seconds: float = 0.2) -> int:
    time.sleep(seconds)
    return os.getpid()


def run_solve(task: SolveTask) -> SolveOut:
    import pyscf
    from qiskit_addon_sqd.fermion import StandardPolicy, solve_sci
    from threadpoolctl import threadpool_limits

    from qcs.sqd_step import unique_ordered

    if task.cpus and hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, task.cpus)
    pyscf.lib.num_threads(task.threads)
    with threadpool_limits(limits=task.threads):
        rss0 = _status_kb("VmRSS") or 0
        can_peak = _reset_peak()
        t0 = time.perf_counter()
        res = solve_sci((task.strs_a, task.strs_b), task.hcore, task.eri, norb=task.norb, nelec=task.nelec,
                        spin_sq=task.spin_sq, max_cycle=task.max_cycle)
        dt = time.perf_counter() - t0
        hwm = _status_kb("VmHWM") if can_peak else None
    peak_mb = max(0.0, (hwm - rss0) / 1024.0) if hwm is not None else float("nan")

    carry_a, carry_b = StandardPolicy(carryover_threshold=task.carryover_threshold).select_carryover(
        res, symmetrize_spin=task.symmetrize_spin)
    if task.symmetrize_spin:  # same as the official loop's _symmetrize_carryover (idempotent)
        carry_a = carry_b = unique_ordered(np.concatenate((carry_a, carry_b)))
    occ = tuple(np.asarray(x) for x in res.orbital_occupancies)
    return SolveOut(
        job_id=task.job_id, iteration=task.iteration, batch=task.batch, energy=float(res.energy),
        occupancies=occ, carryover=(np.asarray(carry_a), np.asarray(carry_b)),
        dim=len(task.strs_a) * len(task.strs_b), n_strings=len(task.strs_a), solve_s=dt, peak_mem_mb=peak_mb,
        pid=os.getpid(),
    )
