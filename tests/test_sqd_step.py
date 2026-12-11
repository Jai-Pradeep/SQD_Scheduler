"""The iteration stepper must reproduce qiskit-addon-sqd's official loop exactly (same seed, fixed settings)."""
from functools import partial

import numpy as np
import pytest
from qiskit_addon_sqd.fermion import diagonalize_fermionic_hamiltonian, solve_sci_batch

from qcs.sampling import load_pool, pool_path, to_bitstring_matrix
from qcs.sqd_step import BatchResult, SQDJob, freq_of_freq
from qcs.worker import SolveTask, run_solve


def run_stepper(pool, shots, spb, nb, iters, seed, max_dim=None):
    job = SQDJob("t", pool, seed=seed)
    job.add_shots(shots)
    energies = []
    for _ in range(iters):
        prep = job.prepare(spb, nb, max_dim)
        outs = [run_solve(SolveTask("t", prep.iteration, i, sa, sb, pool.hcore, pool.eri, pool.norb, pool.nelec,
                                    threads=1, cpus=())) for i, (sa, sb) in enumerate(prep.subspaces)]
        _, e = job.finish([BatchResult(o.energy, o.occupancies, o.carryover) for o in outs])
        energies.append(e - pool.ecore)
    return energies


def run_official(pool, shots, spb, nb, iters, seed, max_dim=None):
    bm = to_bitstring_matrix(pool.alpha[:shots], pool.beta[:shots], pool.norb)
    per_iter = []
    diagonalize_fermionic_hamiltonian(
        pool.hcore, pool.eri, bm, samples_per_batch=spb, norb=pool.norb, nelec=pool.nelec, num_batches=nb,
        energy_tol=-1.0, occupancies_tol=-1.0, max_iterations=iters,  # negative tolerances: never stop early
        sci_solver=partial(solve_sci_batch, spin_sq=0.0, max_cycle=200), symmetrize_spin=True, max_dim=max_dim,
        initial_occupancies=pool.hf_occupancies(), callback=lambda rs: per_iter.append(min(r.energy for r in rs)),
        seed=seed,
    )
    return per_iter


@pytest.mark.parametrize("max_dim", [None, 20])
def test_matches_official_sto6g(max_dim):
    if not pool_path("n2_sto6g", "N2_1.00").exists():
        pytest.skip("run: python scripts/gen_pools.py --problem n2_sto6g --bonds 1.0 1.2 --shots 100000 --p-flip 0")
    pool = load_pool("n2_sto6g", "N2_1.00")
    ours = run_stepper(pool, 5000, 300, 3, 3, seed=7, max_dim=max_dim)
    official = run_official(pool, 5000, 300, 3, 3, seed=7, max_dim=max_dim)
    assert np.allclose(ours, official, atol=1e-9), (ours, official)


@pytest.mark.heavy
def test_matches_official_cas12_noisy():
    pool = load_pool("n2_cas12", "N2_1.10")
    ours = run_stepper(pool, 20000, 400, 2, 3, seed=3)
    official = run_official(pool, 20000, 400, 2, 3, seed=3)
    assert np.allclose(ours, official, atol=1e-8), (ours, official)


def test_freq_of_freq():
    assert freq_of_freq(np.array([5, 5, 6, 7, 7, 7]), k_max=3) == (1, 1, 1)
    assert freq_of_freq(np.array([], dtype=np.int64), k_max=2) == (0, 0)
