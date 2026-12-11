"""Circuit samples without hardware: LUCJ state vector (ffsim) -> shots -> saved pool.

The LUCJ operator is built as in the IBM SQD tutorial (UCJOpSpinBalanced.from_t_amplitudes with CCSD t1/t2,
alpha-alpha pairs on a linear chain). Alpha-beta pairs are [(p, p)] (the tutorial lets the transpiler choose
them for a device; on a simulator there is no device, so we pick the common heavy-hex-like diagonal choice).

Hardware noise is MODELED: each bit of each shot flips independently with probability p_flip. With p_flip=0
every shot has the right Hamming weights and configuration recovery has nothing to fix.

Pool file (data/<problem>/pools/<name>.npz): integrals + shots in a fixed random order. A job that requests
n more shots receives the next n shots of its pool, so every policy sees identical samples.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from qcs import DATA
from qcs.problems import Problem


def lucj_state(p: Problem) -> np.ndarray:
    import ffsim

    pairs_aa = [(i, i + 1) for i in range(p.norb - 1)]
    pairs_ab = [(i, i) for i in range(p.norb)]
    # optimize=True (compressed double factorization) as in the tutorial. Without it, truncating to the LUCJ
    # interaction pairs throws away most of the correlation: the state stays ~99% Hartree-Fock and sampling
    # yields almost no new configurations (measured: 11 vs 134 distinct alpha strings for n2_cas12).
    op = ffsim.UCJOpSpinBalanced.from_t_amplitudes(
        p.t2, t1=p.t1, n_reps=p.n_reps, interaction_pairs=(pairs_aa, pairs_ab), optimize=True
    )
    vec = ffsim.hartree_fock_state(p.norb, p.nelec)
    return ffsim.apply_unitary(vec, op, norb=p.norb, nelec=p.nelec)


def sample_strings(vec: np.ndarray, norb: int, nelec: tuple[int, int], shots: int, rng: np.random.Generator):
    """Sample (alpha_int, beta_int) string pairs from a state vector in PySCF/ffsim determinant order."""
    from pyscf.fci import cistring

    strs_a = cistring.make_strings(range(norb), nelec[0])
    strs_b = cistring.make_strings(range(norb), nelec[1])
    prob = np.abs(vec) ** 2
    prob /= prob.sum()
    idx = rng.choice(prob.size, size=shots, p=prob)
    ia, ib = np.divmod(idx, len(strs_b))
    return strs_a[ia].astype(np.int64), strs_b[ib].astype(np.int64)


def flip_bits(a: np.ndarray, b: np.ndarray, norb: int, p_flip: float, rng: np.random.Generator):
    if p_flip <= 0:
        return a, b
    weights = (1 << np.arange(norb)).astype(np.int64)
    mask_a = (rng.random((len(a), norb)) < p_flip) @ weights
    mask_b = (rng.random((len(b), norb)) < p_flip) @ weights
    return a ^ mask_a, b ^ mask_b


def to_bitstring_matrix(a: np.ndarray, b: np.ndarray, norb: int) -> np.ndarray:
    """Qiskit/SQD layout: one row per shot, [b_{N-1} .. b_0, a_{N-1} .. a_0] (alpha on the right)."""
    bits = np.arange(norb - 1, -1, -1, dtype=np.int64)
    left = ((b[:, None] >> bits) & 1).astype(bool)
    right = ((a[:, None] >> bits) & 1).astype(bool)
    return np.concatenate([left, right], axis=1)


@dataclass
class Pool:
    problem: str
    name: str
    hcore: np.ndarray
    eri: np.ndarray
    ecore: float
    norb: int
    nelec: tuple[int, int]
    alpha: np.ndarray  # shots, in the order they are handed out
    beta: np.ndarray
    p_flip: float

    @property
    def size(self) -> int:
        return len(self.alpha)

    def hf_occupancies(self) -> tuple[np.ndarray, np.ndarray]:
        na, nb = self.nelec
        return (np.array([1.0] * na + [0.0] * (self.norb - na)), np.array([1.0] * nb + [0.0] * (self.norb - nb)))


def pool_path(problem: str, name: str) -> Path:
    return DATA / problem / "pools" / f"{name}.npz"


def save_pool(p: Problem, a: np.ndarray, b: np.ndarray, p_flip: float, seed: int, path: Path | None = None) -> Path:
    path = path or pool_path(p.problem, p.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        path, hcore=p.hcore, eri=p.eri, ecore=p.ecore, norb=p.norb, nelec=np.array(p.nelec),
        alpha=a, beta=b, p_flip=p_flip, seed=seed, problem=p.problem, name=p.name,
        meta=json.dumps(dict(bond=p.bond, e_hf=p.e_hf, e_ccsd=p.e_ccsd, n_reps=p.n_reps)),
    )
    return path


def load_pool(problem: str, name: str) -> Pool:
    z = np.load(pool_path(problem, name))
    return Pool(
        problem=problem, name=name, hcore=z["hcore"], eri=z["eri"], ecore=float(z["ecore"]),
        norb=int(z["norb"]), nelec=tuple(int(x) for x in z["nelec"]),
        alpha=z["alpha"].astype(np.int64), beta=z["beta"].astype(np.int64), p_flip=float(z["p_flip"]),
    )
