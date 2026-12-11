"""Core-slot accounting + a pool of persistent solver worker processes.

Core slots are PHYSICAL cores (one logical CPU per physical core is used for pinning), because SMT siblings share
execution units and the profiling showed little gain past 4 threads per solve. By default slots are taken from the
highest-numbered physical cores so that physical core 0 is left for the runtime process (recovery/subsampling).
"""
from __future__ import annotations

import glob
import multiprocessing as mp
import os
from concurrent.futures import Future, ProcessPoolExecutor

from qcs.worker import SolveTask, init_worker, run_solve, warmup


def physical_cores() -> list[tuple[int, ...]]:
    """Logical CPU ids grouped by physical core, e.g. [(0, 1), (2, 3), ...]. Falls back to one CPU per core."""
    groups = set()
    for path in glob.glob("/sys/devices/system/cpu/cpu[0-9]*/topology/thread_siblings_list"):
        text = open(path).read().strip()
        cpus = []
        for part in text.split(","):
            lo, _, hi = part.partition("-")
            cpus.extend(range(int(lo), int(hi or lo) + 1))
        groups.add(tuple(sorted(cpus)))
    if not groups:
        return [(i,) for i in range(os.cpu_count() or 1)]
    return sorted(groups)


class CoreSlots:
    def __init__(self, total: int, groups: list[tuple[int, ...]] | None = None):
        groups = groups if groups is not None else physical_cores()
        if total > len(groups):
            raise ValueError(f"asked for {total} core slots but this machine has {len(groups)} physical cores")
        chosen = groups[len(groups) - total:]  # leave the lowest physical cores for the runtime process
        self.total = total
        self._free = [g[0] for g in chosen]  # pin to the first logical CPU of each physical core

    @property
    def free(self) -> int:
        return len(self._free)

    def allocate(self, n: int) -> tuple[int, ...]:
        if n < 1 or n > len(self._free):
            raise ValueError(f"cannot allocate {n} cores, {len(self._free)} free")
        cpus, self._free = tuple(self._free[:n]), self._free[n:]
        return cpus

    def release(self, cpus: tuple[int, ...]) -> None:
        self._free.extend(cpus)
        self._free.sort()


class Executor:
    def __init__(self, total_cores: int):
        self.slots = CoreSlots(total_cores)
        # spawn, not fork: forking after OpenMP has been used can deadlock.
        self.pool = ProcessPoolExecutor(max_workers=total_cores, mp_context=mp.get_context("spawn"),
                                        initializer=init_worker)

    def warmup(self) -> None:
        """Start every worker and import heavy modules before the clock starts."""
        futures = [self.pool.submit(warmup, 0.5) for _ in range(self.slots.total)]
        for f in futures:
            f.result()

    def submit(self, task: SolveTask) -> Future:
        return self.pool.submit(run_solve, task)

    def shutdown(self) -> None:
        self.pool.shutdown(wait=True, cancel_futures=True)
