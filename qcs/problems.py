"""Molecular problems for SQD, built the way the IBM SQD tutorial builds them.

Tutorial construction: RHF, frozen core, active space = range(n_frozen, n_frozen + n_active),
CASCI.sort_mo, get_h1cas / get_h2cas, CCSD (with the same frozen orbitals) for LUCJ amplitudes.

Problem ladder (see docs/PROBLEM.md):
  n2_sto6g    8 orbitals   tutorial's simulator example; smoke test only (FCI space 3,136)
  n2_cas12    12 orbitals  6-31G, fast development problem
  n2_cas14    14 orbitals  6-31G, fallback main problem (FCI space ~4.0M)
  n2_631g_fc  16 orbitals  6-31G frozen core, main problem (FCI space ~19.1M)
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

PROBLEMS: dict[str, dict] = {
    "n2_sto6g": dict(basis="sto-6g", n_frozen=2, n_active=None, n_reps=4),
    "n2_cas12": dict(basis="6-31g", n_frozen=2, n_active=12, n_reps=1),
    "n2_cas14": dict(basis="6-31g", n_frozen=2, n_active=14, n_reps=1),
    "n2_631g_fc": dict(basis="6-31g", n_frozen=2, n_active=None, n_reps=1),
}


@dataclass
class Problem:
    problem: str
    name: str  # e.g. N2_1.00
    bond: float
    hcore: np.ndarray
    eri: np.ndarray
    ecore: float  # constant added to electronic energies (nuclear repulsion + frozen core)
    norb: int
    nelec: tuple[int, int]
    t1: np.ndarray
    t2: np.ndarray
    n_reps: int
    e_hf: float
    e_ccsd: float

    @property
    def hf_occupancies(self) -> tuple[np.ndarray, np.ndarray]:
        na, nb = self.nelec
        return (
            np.array([1.0] * na + [0.0] * (self.norb - na)),
            np.array([1.0] * nb + [0.0] * (self.norb - nb)),
        )


def geometry_name(bond: float) -> str:
    return f"N2_{bond:.2f}"


def build_problem(problem: str, bond: float) -> Problem:
    import pyscf
    from pyscf import ao2mo, cc, mcscf, scf

    spec = PROBLEMS[problem]
    mol = pyscf.gto.Mole()
    mol.build(
        atom=[["N", (0, 0, -bond / 2)], ["N", (0, 0, bond / 2)]],
        basis=spec["basis"],
        symmetry="Dooh",
        verbose=0,
    )
    n_frozen = spec["n_frozen"]
    n_active = spec["n_active"] or (mol.nao_nr() - n_frozen)
    active_space = range(n_frozen, n_frozen + n_active)

    mf = scf.RHF(mol).run()
    norb = len(active_space)
    n_electrons = int(sum(mf.mo_occ[active_space]))
    nelec = ((n_electrons + mol.spin) // 2, (n_electrons - mol.spin) // 2)
    cas = mcscf.CASCI(mf, norb, nelec)
    mo = cas.sort_mo(active_space, base=0)
    hcore, ecore = cas.get_h1cas(mo)
    eri = ao2mo.restore(1, cas.get_h2cas(mo), norb)

    frozen = [i for i in range(mol.nao_nr()) if i not in active_space]
    ccsd = cc.CCSD(mf, frozen=frozen).run()
    return Problem(
        problem=problem, name=geometry_name(bond), bond=bond,
        hcore=np.asarray(hcore), eri=np.asarray(eri), ecore=float(ecore), norb=norb, nelec=nelec,
        t1=np.asarray(ccsd.t1), t2=np.asarray(ccsd.t2), n_reps=spec["n_reps"],
        e_hf=float(mf.e_tot), e_ccsd=float(ccsd.e_tot),
    )
