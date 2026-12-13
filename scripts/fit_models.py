"""Fit the shared cost model (qcs/models/cost.py) from profiling CSVs and report how well it predicts held-out pools.

  python scripts/fit_models.py                                   # legacy: data/profile.csv, data/split.json
  python scripts/fit_models.py --profile data/n2_631g_fc/profile_kp.csv --split data/n2_631g_fc/split.json \
        --out data/n2_631g_fc/cost_model.json

Only rows of the TUNING pools are fitted. Held-out pools are used only to print prediction errors, with the job
scale learned from that pool's first k solves (as a policy would learn it online).

CSV columns (aliases accepted): pool, dim, solver_s|solve_s, cores|threads|threads_per_batch,
unique_strings|strings|n_strings, peak_mem_mb. Repeats of the same (pool, dim, cores) are median-ed.
All times are MEASURED solver seconds of one batch.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from qcs import DATA, ROOT  # noqa: E402
from qcs.models.cost import MIN_DIM, fit_memory, fit_time  # noqa: E402

ALIASES = {"solve_s": "solver_s", "threads": "cores", "threads_per_batch": "cores", "strings": "unique_strings",
           "n_strings": "unique_strings"}


def load(paths: list[Path]) -> pd.DataFrame:
    df = pd.concat([pd.read_csv(p).rename(columns=ALIASES) for p in paths], ignore_index=True)
    missing = {"pool", "dim", "cores", "solver_s"} - set(df.columns)
    if missing:
        raise SystemExit(f"profile is missing columns {sorted(missing)}")
    if "unique_strings" not in df:
        df["unique_strings"] = np.sqrt(df["dim"])
    keys = ["pool", "unique_strings", "dim", "cores"]
    return df.groupby(keys, as_index=False).median(numeric_only=True)


def pct_err(pred, meas) -> str:
    e = np.abs(np.asarray(pred) - np.asarray(meas)) / np.asarray(meas) * 100
    return f"median {np.median(e):4.1f}%  worst {e.max():5.1f}%"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", nargs="+", type=Path, default=[DATA / "profile.csv"])
    ap.add_argument("--split", type=Path, default=DATA / "split.json")
    ap.add_argument("--out", type=Path, default=DATA / "cost_model.json")
    ap.add_argument("--min-dim", type=int, default=MIN_DIM)
    args = ap.parse_args()

    df = load(args.profile)
    df = df[df.dim >= args.min_dim]
    split = json.loads(args.split.read_text())
    tune, held = df[df.pool.isin(split["tuning"])], df[df.pool.isin(split["held_out"])]
    if tune.empty:
        raise SystemExit(f"no profile rows for the tuning pools {split['tuning']}")

    alpha, s, scales = fit_time(tune.pool, tune.dim, tune.cores, tune.solver_s)
    print(f"time:   t = scale_job * d^{alpha:.3f} * ({s:.3f} + {1 - s:.3f}/p)    (measured solver seconds)")
    print(f"        serial fraction s = {s:.2f}: speedup at 2/4/8 threads = "
          + "/".join(f"{1 / (s + (1 - s) / p):.2f}" for p in (2, 4, 8)))
    print("        per-pool scale on tuning pools: " + ", ".join(f"{k}={v:.5f}" for k, v in scales.items()))
    mem = None
    if "peak_mem_mb" in tune:
        mem = fit_memory(tune.unique_strings, tune.cores, tune.peak_mem_mb)
        print(f"memory: m = ({mem['m0']:.1f} + {mem['b']:.2g} * n^{mem['g']:.2f}) * (1 + {mem['k']:.3f}*(p-1))  MB")

    def shape(d, p):
        return alpha * np.log(d) + np.log(s + (1 - s) / p)

    if not held.empty:
        print("\nHeld-out time prediction: scale from the pool's k smallest solves, predicting every larger size at "
              "all thread counts")
        for pool, g in held.groupby("pool"):
            g = g.sort_values("dim")
            out = []
            for k in (1, 2, 3):
                c = g.head(k)
                lc = np.mean(np.log(c.solver_s) - shape(c.dim, c.cores))
                r = g[g.dim > c.dim.max()]
                if len(r):
                    out.append(f"k={k}: {pct_err(np.exp(lc + shape(r.dim, r.cores)), r.solver_s)}")
            print(f"  {pool}  " + "   ".join(out))
        if mem is not None:
            m = held
            pred = (mem["m0"] + mem["b"] * m.unique_strings ** mem["g"]) * (1 + mem["k"] * (m.cores - 1))
            print(f"Held-out memory prediction: {pct_err(pred, m.peak_mem_mb)}")

    model = dict(time=dict(alpha=alpha, s=s), min_dim=args.min_dim, fitted_on=split["tuning"],
                 default_log_scale=float(np.mean(np.log(list(scales.values())))),
                 profiles=[str(p.resolve().relative_to(ROOT)) if p.resolve().is_relative_to(ROOT) else str(p)
                           for p in args.profile],
                 note="time scale is per job and is learned online; see qcs/models/cost.py")
    if mem is not None:
        model["memory"] = mem
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(model, indent=1))
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
