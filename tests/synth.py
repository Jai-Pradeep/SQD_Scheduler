"""Synthetic JobView / IterationRecord builders for fast tests (no solves, no pools)."""
from __future__ import annotations

from collections.abc import Sequence

from qcs.types import IterationRecord, JobView


def make_record(job_id: str, it: int, batch_energies: Sequence[float], best: float | None = None,
                dims: Sequence[int] | None = None, strings: Sequence[int] | None = None, threads: int = 1,
                solve_s: Sequence[float] | None = None, prep_s: float = 0.1, shots: int = 20_000,
                t_start: float = 0.0) -> IterationRecord:
    e = tuple(float(x) for x in batch_energies)
    k = len(e)
    dims = tuple(dims) if dims is not None else (40_000,) * k
    strings = tuple(strings) if strings is not None else tuple(int(round(d ** 0.5)) for d in dims)
    solve_s = tuple(solve_s) if solve_s is not None else (2.0,) * k
    t_end = t_start + prep_s + max(solve_s)
    return IterationRecord(
        job_id=job_id, iteration=it, t_start=t_start, t_end=t_end, shots_used=shots, n_unique_bitstrings=1000,
        n_valid_fraction=0.8, samples_per_batch=1000, num_batches=k, threads_per_batch=threads, max_dim=None,
        batch_dims=dims, batch_strings=strings, batch_energies=e, energy=min(e),
        best_energy=min(e) if best is None else best, batch_solve_s=solve_s, batch_peak_mem_mb=(10.0,) * k,
        prep_s=prep_s, classical_wall_s=t_end - t_start, core_seconds=threads * sum(solve_s))


def make_job(job_id: str, shots: int = 0, remaining: int = 100_000, freq_a: Sequence[int] = (0,) * 10,
             freq_b: Sequence[int] | None = None, n_unique: tuple[int, int] = (0, 0),
             history: Sequence[IterationRecord] = (), arrival: float = 0.0) -> JobView:
    fa = tuple(freq_a) + (0,) * (10 - len(freq_a))
    fb = tuple(freq_b if freq_b is not None else freq_a)
    fb = fb + (0,) * (10 - len(fb))
    return JobView(job_id=job_id, problem="synthetic", norb=16, nelec=(5, 5), arrival=arrival,
                   shots_available=shots, shots_remaining_in_pool=remaining, string_freq_alpha=fa,
                   string_freq_beta=fb, n_unique_alpha=n_unique[0], n_unique_beta=n_unique[1],
                   history=tuple(history))
