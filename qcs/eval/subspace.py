"""Error versus subspace size: do the scheduler's settings matter only through the subspace they buy?

STATUS: written by Dev A (Jai, with Claude Code) for the grid_v1 analysis, 2026-12-12/13. NOT yet reviewed by
Dev B, who owns qcs/eval (docs/ARCHITECTURE.md). Results from this module are analysis outputs, not reviewed code.

  python -m qcs.eval.subspace data/n2_631g_fc/telemetry/grid_v1 --out results/analysis_prelim

Unit of analysis: one iteration of one run. x = dimension of the batch that gave that iteration's lowest energy
(observable), y = that iteration's energy error vs the exact reference (derived, evaluation only).
Per geometry we fit log10(err) = a + slope * log10(dim) and ask how much of the variation the fit leaves to the
settings (shots, b, K, t): if the residuals do not depend on the settings, the settings act only through the
subspace dimension ("collapse"), and the scheduling question reduces to how much subspace each job should get.
Also fits measured solve time vs dimension (the cost side).

Labels: [measured] solve time; [observable] dimension; [derived] error, fits. One seed per configuration: the
residual spread includes run-to-run randomness that cannot be separated from setting effects here.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from qcs.eval.headroom import COLORS, MARKERS, _plain_log, md_table
from qcs.eval.metrics import reference_energy


def load_iterations(grid_dir: Path):
    rows, solves = [], []
    for rdir in sorted((Path(grid_dir) / "runs").iterdir()):
        if rdir.name.startswith(".") or not (rdir / "summary.json").exists():
            continue
        cfg = json.loads((rdir / "config.json").read_text())
        r = cfg["run"]
        e_ref = reference_energy(cfg["problem"], r["geometry"])
        for line in (rdir / "telemetry.jsonl").read_text().splitlines():
            ev = json.loads(line)
            if ev["type"] != "iteration":
                continue
            i = int(np.argmin(ev["batch_energies"]))
            rows.append(dict(geometry=r["geometry"], shots=r["shots"], b=r["samples_per_batch"],
                             K=r["num_batches"], t=ev["iteration"] + 1, dim=ev["batch_dims"][i],
                             err_mha=(ev["batch_energies"][i] - e_ref) * 1e3))
            for d, s in zip(ev["batch_dims"], ev["batch_solve_s"]):
                solves.append(dict(geometry=r["geometry"], K=r["num_batches"], dim=d, solve_s=s))
    return rows, solves


def fit_loglog(x, y):
    X = np.column_stack([np.ones(len(x)), np.log10(x)])
    coef, *_ = np.linalg.lstsq(X, np.log10(y), rcond=None)
    pred = X @ coef
    res = np.log10(y) - pred
    ss_tot = np.sum((np.log10(y) - np.log10(y).mean()) ** 2)
    r2 = 1 - np.sum(res ** 2) / ss_tot if ss_tot > 0 else float("nan")
    return coef, res, r2


def analyse(rows, solves):
    out = dict(fits=[], factors=[], cost=[])
    by_g = defaultdict(list)
    for r in rows:
        by_g[r["geometry"]].append(r)
    for g, rs in sorted(by_g.items()):
        rs = [r for r in rs if r["err_mha"] > 0]
        x = np.array([r["dim"] for r in rs], float)
        y = np.array([r["err_mha"] for r in rs], float)
        coef, res, r2 = fit_loglog(x, y)
        for r, e in zip(rs, res):
            r["resid_log10"] = float(e)
        out["fits"].append(dict(geometry=g, n=len(rs), slope=coef[1], r2=r2, resid_sd_factor=10 ** np.std(res),
                                dim_min=int(x.min()), dim_max=int(x.max())))
        for fac in ("shots", "b", "K", "t"):
            lv = defaultdict(list)
            for r in rs:
                lv[r[fac]].append(r["resid_log10"])
            means = {k: float(np.mean(v)) for k, v in lv.items()}
            if len(means) > 1:
                spread = max(means.values()) - min(means.values())
                out["factors"].append(dict(geometry=g, factor=fac, levels=len(means),
                                           error_ratio_between_levels=10 ** spread,
                                           level_means={str(k): round(10 ** v, 3) for k, v in sorted(means.items())}))
    by_k = defaultdict(list)
    for s in solves:
        by_k[s["K"]].append(s)
    for k, ss in sorted(by_k.items()):
        x = np.array([s["dim"] for s in ss], float)
        y = np.array([s["solve_s"] for s in ss], float)
        coef, res, r2 = fit_loglog(x, y)
        out["cost"].append(dict(K=k, n=len(ss), alpha=coef[1], r2=r2, resid_sd_factor=10 ** np.std(res)))
    return out


def plot(rows, out_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(5.8, 4.0))
    for i, g in enumerate(sorted({r["geometry"] for r in rows})):
        rs = [r for r in rows if r["geometry"] == g and r["err_mha"] > 0]
        ax.scatter([r["dim"] for r in rs], [r["err_mha"] for r in rs], s=14, color=COLORS[i % 3],
                   marker=MARKERS[i % 3], edgecolors="white", linewidths=0.5, label=g, alpha=0.85)
    ax.set_xscale("log"); ax.set_yscale("log"); _plain_log(ax)
    ax.set_xlabel("dimension of the best batch's subspace [observable]")
    ax.set_ylabel("iteration error vs exact, mHa [derived]")
    ax.grid(True, color="#eeeeee", lw=0.8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(fontsize=8, frameon=False)
    ax.set_title("Error vs subspace size, every iteration of every run", fontsize=10)
    fig.tight_layout()
    fig.savefig(out_dir / "subspace_error_vs_dim.png", dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("grid_dir")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows, solves = load_iterations(Path(a.grid_dir))
    res = analyse(rows, solves)
    n_runs = len({(r["geometry"], r["shots"], r["b"], r["K"]) for r in rows})
    L = [f"# Error vs subspace size ({n_runs} runs, PRELIMINARY unless the grid is complete)\n",
         "Per geometry, fit log10(error) = a + slope * log10(dim) over every iteration of every run. "
         "*Residual factor* = typical multiplicative scatter around the fit. *Error ratio between levels* = how "
         "much the mean residual differs between the levels of a setting: close to 1.0 means that setting acts "
         "only through the dimension. One seed per configuration, so randomness and setting effects are mixed. "
         "[observable] dim, [derived] error and fits.\n",
         md_table(["geometry", "points", "slope", "R^2", "residual factor", "dim range"],
                  [[f["geometry"], f["n"], f"{f['slope']:.2f}", f"{f['r2']:.2f}", f"x{f['resid_sd_factor']:.2f}",
                    f"{f['dim_min']:,} - {f['dim_max']:,}"] for f in res["fits"]]) + "\n",
         "**Do settings matter beyond the dimension?** (mean residual by level, as an error multiplier)\n",
         md_table(["geometry", "setting", "levels", "error ratio between levels", "per level"],
                  [[f["geometry"], f["factor"], f["levels"], f"{f['error_ratio_between_levels']:.2f}",
                    ", ".join(f"{k}: x{v}" for k, v in f["level_means"].items())] for f in res["factors"]]) + "\n",
         "**Cost side: solve time vs dimension** [measured], log-log fit per batch count K (K > 1 batches run "
         "concurrently on separate cores):\n",
         md_table(["K", "solves", "alpha (time ~ dim^alpha)", "R^2", "residual factor"],
                  [[c["K"], c["n"], f"{c['alpha']:.2f}", f"{c['r2']:.2f}", f"x{c['resid_sd_factor']:.2f}"]
                   for c in res["cost"]]) + "\n"]
    (out_dir / "subspace.md").write_text("\n".join(L))
    (out_dir / "subspace.json").write_text(json.dumps(res, indent=1, default=float))
    plot(rows, out_dir)
    print(f"wrote {out_dir}/subspace.md ({n_runs} runs)")


if __name__ == "__main__":
    main()
