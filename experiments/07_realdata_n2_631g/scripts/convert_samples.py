"""Convert the public N2/6-31G hardware samples to a plain (pickle-free) .npz, WITHOUT unpickling.

Source: jrm874/sqd_data_repository @ 865bd762, experiments/N2_6-31G/experiment_data.zip -> 2023-11-17T14_14.npy,
an object-dtype .npy (= a pickle) of 48 {bitstring: weight} dicts. The pickle is never loaded: its opcode stream is
parsed with pickletools.genops, which executes nothing. Only three GLOBALs are allowed (numpy's ndarray rebuild);
anything else aborts.

Run with system python, isolated:  python3 -I convert_samples.py <zip> <out.npz> <provenance.json>
"""
import hashlib
import io
import json
import pickletools
import sys
import zipfile

import numpy as np

MEMBER = "experiment_data/2023-11-17T14_14.npy"
ALLOWED_GLOBALS = {"numpy.core.multiarray _reconstruct", "numpy ndarray", "numpy dtype"}
N_GEOM, PER_GEOM = 24, 2
LABELS = [f"{x:.1f}" for x in np.arange(0.70, 3.01, 0.10)]  # their load_data_dict.py order
LABEL = "1.0"
NORB = 16
SHUFFLE_SEED = 0


def parse(raw: bytes):
    """Return the list of dicts as (keys, weights) in file order. Raises on anything unexpected."""
    assert raw[:6] == b"\x93NUMPY", "not an .npy file"
    hlen = int.from_bytes(raw[8:10], "little")
    header = raw[10:10 + hlen].decode("latin1")
    assert "'descr': '|O'" in header and "'shape': (48,)" in header, header
    memo, last, dicts, cur, key = {}, None, [], None, None
    for op, arg, _ in pickletools.genops(io.BytesIO(raw[10 + hlen:])):
        n = op.name
        if n in ("GLOBAL", "STACK_GLOBAL"):
            if str(arg) not in ALLOWED_GLOBALS:
                raise ValueError(f"disallowed global in pickle: {arg!r}")
            continue
        if n in ("NEWOBJ", "NEWOBJ_EX", "OBJ", "INST", "EXT1", "EXT2", "EXT4", "PERSID", "BINPERSID"):
            raise ValueError(f"unexpected object-construction opcode: {n}")
        if n == "EMPTY_DICT":
            cur = ([], []); dicts.append(cur); key = None; continue
        if n in ("BINPUT", "LONG_BINPUT", "PUT"):
            memo[arg] = last; continue
        if n == "MEMOIZE":
            memo[len(memo)] = last; continue
        if n in ("BINUNICODE", "SHORT_BINUNICODE", "BINUNICODE8"):
            v = arg
        elif n in ("BINGET", "LONG_BINGET", "GET"):
            v = memo[arg]
        elif n == "BINFLOAT":
            v = float(arg)
        else:
            v = None
        last = v
        if cur is None or v is None:
            continue
        if isinstance(v, str):
            if key is not None or len(v) != 2 * NORB or set(v) - {"0", "1"}:
                raise ValueError(f"unexpected key {v!r}")
            key = v
        elif isinstance(v, float):
            if key is None:
                raise ValueError("value without key")
            cur[0].append(key); cur[1].append(v); key = None
    if len(dicts) != N_GEOM * PER_GEOM:
        raise ValueError(f"expected 48 dicts, found {len(dicts)}")
    return dicts


def to_ints(keys):
    """Qiskit order: string index 0 is the highest bit. Left 16 = beta (qubits 31..16), right 16 = alpha (15..0)."""
    arr = np.frombuffer("".join(keys).encode(), dtype=np.uint8).reshape(len(keys), 2 * NORB) - ord("0")
    w = (1 << np.arange(NORB - 1, -1, -1)).astype(np.int64)
    beta = arr[:, :NORB].astype(np.int64) @ w
    alpha = arr[:, NORB:].astype(np.int64) @ w
    return alpha, beta


def main():
    zpath, out, prov_path = sys.argv[1:4]
    zbytes = open(zpath, "rb").read()
    raw = zipfile.ZipFile(io.BytesIO(zbytes)).read(MEMBER)
    dicts = parse(raw)
    gi = LABELS.index(LABEL)
    entries = [gi * PER_GEOM + k for k in range(PER_GEOM)]
    A, Bt, W, E, C = [], [], [], [], []
    per_entry = []
    for e in entries:
        keys, wts = dicts[e]
        wts = np.array(wts)
        a, b = to_ints(keys)
        x = wts * 50000
        cnt = np.maximum(1, np.rint(x)).astype(np.int64)
        per_entry.append(dict(entry=e, n_keys=len(keys), n_unique_keys=len(set(keys)), weight_sum=float(wts.sum()),
                              weight_min=float(wts.min()), weight_max=float(wts.max()), n_negative=int((wts < 0).sum()),
                              w_x50000_hist={str(k): int(v) for k, v in zip(*np.unique(cnt, return_counts=True))},
                              max_abs_rounding_residual=float(np.abs(x - np.rint(x)).max()),
                              mean_abs_rounding_residual=float(np.abs(x - np.rint(x)).mean()),
                              shots=int(cnt.sum())))
        A.append(a); Bt.append(b); W.append(wts); E.append(np.full(len(a), e)); C.append(cnt)
    alpha_u, beta_u, w, entry, counts = map(np.concatenate, (A, Bt, W, E, C))
    # Expand to shots (count copies) and fix an order (irrelevant when all shots are used; recorded anyway).
    idx = np.repeat(np.arange(len(alpha_u)), counts)
    np.random.default_rng(SHUFFLE_SEED).shuffle(idx)
    np.savez_compressed(out, alpha_unique=alpha_u, beta_unique=beta_u, weight=w, entry=entry, count=counts,
                        shot_alpha=alpha_u[idx], shot_beta=beta_u[idx], norb=NORB, nelec=np.array([5, 5]))
    prov = dict(
        source=dict(repo="https://github.com/jrm874/sqd_data_repository", commit="865bd762d3f96ee79bb362eb3dd46951b48b426e",
                    file="experiments/N2_6-31G/experiment_data.zip", zip_git_blob_sha1=hashlib.sha1(
                        b"blob %d\0" % len(zbytes) + zbytes).hexdigest(),
                    zip_sha256=hashlib.sha256(zbytes).hexdigest(), member=MEMBER,
                    member_sha256=hashlib.sha256(raw).hexdigest()),
        method="pickletools.genops opcode parse; the pickle was never loaded/unpickled; allowed globals: "
               + ", ".join(sorted(ALLOWED_GLOBALS)),
        label=LABEL, bond_angstrom=float(LABEL) * 1.0975135, entries=entries,
        n_dicts_in_file=len(dicts),
        assumptions=[
            "Entry mapping: dicts 2i, 2i+1 belong to bond label arange(0.70, 3.01, 0.10)[i] (their load_data_dict.py); "
            "label 1.0 -> entries 6, 7. Their bond labels are multiples of 1.0975135 Angstrom (README).",
            "Bit order: Qiskit convention; character 0 = highest qubit. Left 16 chars = qubits 31..16 = beta orbitals "
            "15..0; right 16 = qubits 15..0 = alpha orbitals 15..0 (ffsim JW: alpha first). Verified separately.",
            "Counts: weights are normalized (not integer counts); count = max(1, round(w * 50000)). Residuals recorded.",
            f"Shot order: none in the source; strings expanded by count and shuffled with numpy default_rng({SHUFFLE_SEED}).",
            "The two dicts per label are treated as one pool (concatenated); keys repeated across the two dicts are "
            "kept as separate shots.",
        ],
        per_entry=per_entry,
        overlap_keys_between_entries=int(len(set(dicts[entries[0]][0]) & set(dicts[entries[1]][0]))),
        total_shots=int(counts.sum()), total_unique_rows=int(len(alpha_u)),
        output=out,
    )
    json.dump(prov, open(prov_path, "w"), indent=1)
    print(json.dumps({k: prov[k] for k in ("entries", "total_shots", "total_unique_rows", "per_entry",
                                          "overlap_keys_between_entries")}, indent=1))


if __name__ == "__main__":
    main()
