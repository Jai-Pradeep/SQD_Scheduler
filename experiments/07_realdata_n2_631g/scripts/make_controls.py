"""Build control sample files from the converted hardware samples (procedures in CONTROLS.md).

    python3 -I scripts/make_controls.py        (run from QCS-realdata/)
"""
import hashlib
import json
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parents[1]
NORB, SEED_A = 16, 20261213
SRC = R / "data/hw_N2_1.0975.npz"


def to_bits(x):
    return ((x[:, None] >> np.arange(NORB)) & 1).astype(np.uint8)  # column i = orbital i


def from_bits(m):
    return (m.astype(np.int64) << np.arange(NORB)).sum(1)


def reverse16(x):
    return from_bits(to_bits(x)[:, ::-1])


z = dict(np.load(SRC, allow_pickle=False))
assert np.all(z["count"] == 1) and len(z["shot_alpha"]) == len(z["alpha_unique"]) == 100000
# Shots are a permutation of the unique rows (count 1 each). Recover the row index of each shot so the unique-row
# arrays can be transformed consistently.
key_u = z["alpha_unique"] * (1 << NORB) + z["beta_unique"]
key_s = z["shot_alpha"] * (1 << NORB) + z["shot_beta"]
order = np.argsort(key_u)
shot_row = order[np.searchsorted(key_u[order], key_s)]
assert np.array_equal(key_u[shot_row], key_s)


def write(name, ua, ub, extra):
    out = dict(z)
    out.update(alpha_unique=ua, beta_unique=ub, shot_alpha=ua[shot_row], shot_beta=ub[shot_row])
    path = R / "data" / name
    np.savez_compressed(path, **out)
    a, b = out["shot_alpha"], out["shot_beta"]
    chk = dict(file=name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(), shots=int(len(a)),
               alpha_weights_identical=bool(np.array_equal(np.bitwise_count(a), np.bitwise_count(z["shot_alpha"]))),
               beta_weights_identical=bool(np.array_equal(np.bitwise_count(b), np.bitwise_count(z["shot_beta"]))),
               valid_5_5=int(((np.bitwise_count(a) == 5) & (np.bitwise_count(b) == 5)).sum()),
               counts_identical=bool(np.array_equal(out["count"], z["count"])),
               frac_shots_changed=float(((a != z["shot_alpha"]) | (b != z["shot_beta"])).mean()),
               distinct_shots=int(len(np.unique(a * (1 << NORB) + b))),
               mean_occ_alpha=[round(float(v), 4) for v in to_bits(a).mean(0)],
               mean_occ_beta=[round(float(v), 4) for v in to_bits(b).mean(0)], **extra)
    return chk


rng = np.random.default_rng(SEED_A)
ua_A = from_bits(rng.permuted(to_bits(z["alpha_unique"]), axis=1))
ub_A = from_bits(rng.permuted(to_bits(z["beta_unique"]), axis=1))
cA = write("ctrlA_random_N2_1.0975.npz", ua_A, ub_A,
           dict(procedure="per-row independent uniform permutation of the 16 orbital positions, alpha then beta, "
                          "numpy.random.default_rng(20261213).permuted(axis=1)", seed=SEED_A,
                numpy_version=np.__version__))

ua_B, ub_B = reverse16(z["alpha_unique"]), reverse16(z["beta_unique"])
assert np.array_equal(reverse16(ua_B), z["alpha_unique"]) and np.array_equal(reverse16(ub_B), z["beta_unique"])
cB = write("ctrlB_reversed_N2_1.0975.npz", ua_B, ub_B,
           dict(procedure="bit-reverse within each 16-bit register (orbital i -> 15 - i); alpha and beta not swapped",
                double_reverse_is_identity=True))

prov = dict(source=str(SRC.name), source_sha256=hashlib.sha256(SRC.read_bytes()).hexdigest(),
            original_mean_occ_alpha=[round(float(v), 4) for v in to_bits(z["shot_alpha"]).mean(0)],
            controls=[cA, cB])
(R / "data/controls_provenance.json").write_text(json.dumps(prov, indent=1))
for c in (cA, cB):
    print({k: v for k, v in c.items() if not k.startswith("mean_occ")})
print("orig occ alpha:", prov["original_mean_occ_alpha"])
print("A    occ alpha:", cA["mean_occ_alpha"])
print("B    occ alpha:", cB["mean_occ_alpha"])
