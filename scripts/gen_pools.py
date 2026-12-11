"""Generate LUCJ sample pools (and exact reference energies) for one problem.

  python scripts/gen_pools.py --problem n2_sto6g --bonds 1.0
  python scripts/gen_pools.py --problem n2_cas12 --shots 200000 --p-flip 0.01
  python scripts/gen_pools.py --problem n2_631g_fc --shots 200000 --p-flip 0.01 --no-ref   # FCI later/separately

Writes data/<problem>/pools/<name>.npz, data/<problem>/ref/<name>.json (EVALUATION ONLY) and, if missing,
data/<problem>/split.json. Never overwrites split.json: the tuning/held-out split is fixed once chosen.
"""
import argparse
import json
import time

import numpy as np

from qcs import DATA
from qcs.eval.reference import fci_energy
from qcs.problems import PROBLEMS, build_problem
from qcs.sampling import flip_bits, lucj_state, sample_strings, save_pool

DEFAULT_BONDS = [0.9, 1.0, 1.1, 1.3, 1.6, 2.0]
DEFAULT_TUNING = [1.0, 1.3, 2.0]
DEFAULT_HELD_OUT = [0.9, 1.1, 1.6]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--problem", required=True, choices=sorted(PROBLEMS))
    ap.add_argument("--bonds", nargs="*", type=float, default=DEFAULT_BONDS)
    ap.add_argument("--shots", type=int, default=200_000)
    ap.add_argument("--p-flip", type=float, default=0.01)
    ap.add_argument("--seed", type=int, default=12345)
    ap.add_argument("--no-ref", action="store_true", help="skip the exact (FCI) reference")
    ap.add_argument("--ref-only", action="store_true", help="only compute missing references")
    ap.add_argument("--ref-max-memory", type=int, default=4000, help="MB for the FCI solver")
    args = ap.parse_args()

    root = DATA / args.problem
    (root / "ref").mkdir(parents=True, exist_ok=True)
    for i, bond in enumerate(args.bonds):
        t0 = time.time()
        p = build_problem(args.problem, bond)
        msg = f"{args.problem} {p.name}: norb={p.norb} nelec={p.nelec} HF={p.e_hf:.6f} CCSD={p.e_ccsd:.6f}"
        if not args.ref_only:
            rng = np.random.default_rng(args.seed + 1000 * i)
            vec = lucj_state(p)
            a, b = sample_strings(vec, p.norb, p.nelec, args.shots, rng)
            a, b = flip_bits(a, b, p.norb, args.p_flip, rng)
            path = save_pool(p, a, b, args.p_flip, args.seed + 1000 * i)
            msg += f" shots={args.shots} p_flip={args.p_flip} -> {path.relative_to(DATA.parent)}"
        print(msg, flush=True)
        ref_file = root / "ref" / f"{p.name}.json"
        if not args.no_ref and not ref_file.exists():
            t1 = time.time()
            e = fci_energy(p, args.ref_max_memory)
            ref_file.write_text(json.dumps({"e_ref": e, "method": "FCI (active space)", "seconds": time.time() - t1}))
            print(f"  FCI reference E={e:.9f}  ({time.time() - t1:.0f}s)", flush=True)
        print(f"  done in {time.time() - t0:.0f}s", flush=True)

    split = root / "split.json"
    if not split.exists():
        names = {f"N2_{b:.2f}" for b in args.bonds}
        split.write_text(json.dumps({
            "tuning": [f"N2_{b:.2f}" for b in DEFAULT_TUNING if f"N2_{b:.2f}" in names],
            "held_out": [f"N2_{b:.2f}" for b in DEFAULT_HELD_OUT if f"N2_{b:.2f}" in names],
        }, indent=1))
        print(f"wrote {split.relative_to(DATA.parent)}")
