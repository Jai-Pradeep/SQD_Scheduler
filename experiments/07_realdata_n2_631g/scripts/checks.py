"""Pre-run checks: integrals vs published RHF, geometry (independent PySCF build), electron count, bit order.

Run in the project venv with PYTHONPATH=<QCS-grid>. Reads only files under QCS-realdata/ (and imports qcs code).
Published reference energies are used here only to check the integrals (RHF), never as SQD input.
"""
import json
import sys
from pathlib import Path

import numpy as np
from pyscf import ao2mo
from pyscf.tools import fcidump

R = Path(__file__).resolve().parents[1]
out = {}

# ---- integrals -------------------------------------------------------------------------------------------------
fd = fcidump.read(str(R / "downloads/R_16_1.00_fcidump.txt"), verbose=False)
norb, nelec_total, ecore = fd["NORB"], fd["NELEC"], float(fd["ECORE"])
h1 = np.asarray(fd["H1"])
h2 = ao2mo.restore(1, fd["H2"], norb)
na = nb = nelec_total // 2
occ = range(na)
e_hf_det = ecore + 2 * sum(h1[i, i] for i in occ) + sum(2 * h2[i, i, j, j] - h2[i, j, j, i] for i in occ for j in occ)
pub_rhf = -108.86777368  # energies_n2_6-31g.txt, row 1.00
out["fcidump"] = dict(norb=norb, nelec=nelec_total, ms2=fd.get("MS2"), ecore=ecore,
                      hermitian_h1=bool(np.allclose(h1, h1.T)), eri_8fold_symmetric=bool(
                          np.allclose(h2, h2.transpose(1, 0, 2, 3)) and np.allclose(h2, h2.transpose(2, 3, 0, 1))),
                      e_hf_determinant=e_hf_det, published_rhf=pub_rhf,
                      diff_mha=1000 * (e_hf_det - pub_rhf),
                      h1_diag=[float(x) for x in np.diag(h1)])

# ---- independent geometry check: our own PySCF build at 1.0975135 A ------------------------------------------------
from qcs.problems import build_problem  # noqa: E402  (QCS-grid code, unmodified)

bond = 1.0 * 1.0975135
p = build_problem("n2_631g_fc", bond)
out["pyscf_rebuild"] = dict(bond_angstrom=bond, e_rhf=p.e_hf, diff_vs_published_rhf_mha=1000 * (p.e_hf - pub_rhf),
                            ecore=p.ecore, diff_ecore_vs_fcidump=p.ecore - ecore,
                            max_abs_diff_h1_diag=float(np.max(np.abs(np.diag(p.hcore) - np.diag(h1)))),
                            max_abs_diff_abs_h1=float(np.max(np.abs(np.abs(p.hcore) - np.abs(h1)))),
                            norb=p.norb, nelec=list(p.nelec))

# ---- samples ---------------------------------------------------------------------------------------------------
z = np.load(R / "data/hw_N2_1.0975.npz", allow_pickle=False)
a, b = z["shot_alpha"], z["shot_beta"]
wa, wb = np.bitwise_count(a), np.bitwise_count(b)
valid = (wa == 5) & (wb == 5)
out["samples"] = dict(shots=int(len(a)), unique_rows=int(len(z["alpha_unique"])),
                      weight_sum_per_entry=[float(z["weight"][z["entry"] == e].sum()) for e in np.unique(z["entry"])],
                      negatives=int((z["weight"] < 0).sum()),
                      valid_5_5=int(valid.sum()), valid_fraction=float(valid.mean()),
                      alpha_weight_hist={int(k): int(v) for k, v in zip(*np.unique(wa, return_counts=True))},
                      beta_weight_hist={int(k): int(v) for k, v in zip(*np.unique(wb, return_counts=True))})


def occupation(strs):
    return [float(((strs >> i) & 1).mean()) for i in range(norb)]


hf = (1 << 5) - 1
va, vb = a[valid], b[valid]
rev = lambda x: int(f"{x:016b}"[::-1], 2)  # noqa: E731
out["bit_order"] = dict(
    note="orbital i = bit i (qcs/ffsim convention). Correct order -> occupation high for orbitals 0-4, low for 11-15; "
         "reversed order would show the opposite. alpha/beta swap is not distinguishable here (5,5) and does not "
         "matter under symmetrize_spin.",
    occupation_alpha_valid_shots=occupation(va), occupation_beta_valid_shots=occupation(vb),
    occupation_alpha_all_shots=occupation(a), occupation_beta_all_shots=occupation(b),
    hf_alpha_count_valid=int((va == hf).sum()), hf_beta_count_valid=int((vb == hf).sum()),
    reversed_hf_alpha_count_valid=int((va == rev(hf)).sum()),
    top5_alpha_valid=[(f"{int(s):016b}", int(c)) for s, c in sorted(zip(*np.unique(va, return_counts=True)),
                                                                     key=lambda t: -t[1])[:5]],
    hf_pair_count_all=int(((a == hf) & (b == hf)).sum()),
)
lo = np.mean(out["bit_order"]["occupation_alpha_valid_shots"][:5] + out["bit_order"]["occupation_beta_valid_shots"][:5])
hi = np.mean(out["bit_order"]["occupation_alpha_valid_shots"][11:] + out["bit_order"]["occupation_beta_valid_shots"][11:])
out["bit_order"]["mean_occ_orbitals_0_4"] = float(lo)
out["bit_order"]["mean_occ_orbitals_11_15"] = float(hi)

json.dump(out, open(R / "results/checks.json", "w"), indent=1)
print(json.dumps({k: {kk: vv for kk, vv in v.items() if "occupation" not in kk and kk != "h1_diag"}
                  for k, v in out.items()}, indent=1))
print("occ alpha valid:", np.round(out["bit_order"]["occupation_alpha_valid_shots"], 3))
print("occ beta  valid:", np.round(out["bit_order"]["occupation_beta_valid_shots"], 3))
print("occ alpha all  :", np.round(out["bit_order"]["occupation_alpha_all_shots"], 3))
