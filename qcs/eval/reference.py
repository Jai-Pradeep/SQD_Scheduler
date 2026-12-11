"""Exact (FCI, active-space) reference energies. Lives in qcs.eval because only evaluation may touch them."""
from __future__ import annotations

from qcs.problems import Problem


def fci_energy(p: Problem, max_memory_mb: int = 4000) -> float:
    from pyscf import fci

    solver = fci.direct_spin1.FCI()
    solver.max_memory = max_memory_mb
    solver.conv_tol = 1e-10
    e, _ = solver.kernel(p.hcore, p.eri, p.norb, p.nelec)
    return float(e) + p.ecore
