"""Report assets: two new figures and a tables JSON, computed from the raw grid_v1 telemetry.

Usage: make_assets.py <grid_v1 dir> <OUT>, reading OUT/assets/data/replay_v0_81.json and writing OUT/figures/ and
OUT/assets/data/tables.json. From the repository root (copy of the original; only this docstring was changed):
    mkdir -p /tmp/assets/assets/data && cp experiments/05_replay_v0_81/replay_v0_81.json /tmp/assets/assets/data/
    PYTHONPATH=$PWD python experiments/05_replay_v0_81/make_assets.py data/n2_631g_fc/telemetry/grid_v1 /tmp/assets

Inputs : grid_v1 runs (config.json, telemetry.jsonl), replay_v0_81.json (from scripts/replay_validate.py,
         originally branch feat/runtime-replay-validation, d513b79).
Outputs: figures/fig_error_vs_dim.{pdf,png}, figures/fig_replay_vs_live.{pdf,png}, assets/data/tables.json
Errors vs FCI use qcs.eval.metrics.reference_energy (reference energies are read only inside qcs/eval).
"""
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from qcs.eval.metrics import reference_energy  # noqa: E402

G, R = Path(sys.argv[1]), Path(sys.argv[2])
FIG, DATA = R / "figures", R / "assets" / "data"
FIG.mkdir(parents=True, exist_ok=True)
GEO = {"N2_1.00": ("1.00 Å", "#257de0", "o"), "N2_1.30": ("1.30 Å", "#f47230", "s"),
       "N2_2.00": ("2.00 Å", "#00b894", "^")}
RAMP = ["#84b9f3", "#257de0", "#0f4a96"]
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "legend.frameon": False,
                     "savefig.bbox": "tight", "pdf.fonttype": 42})

runs = []
for d in sorted((G / "runs").iterdir()):
    cfg = json.loads((d / "config.json").read_text())
    ev = [json.loads(x) for x in (d / "telemetry.jsonl").read_text().splitlines() if x.strip()]
    runs.append(dict(r=cfg["run"], problem=cfg["problem"], commit=cfg["git"]["commit"][:7],
                     its=[e for e in ev if e["type"] == "iteration"], q=[e for e in ev if e["type"] == "quantum"]))
ref = {g: reference_energy("n2_631g_fc", g) for g in GEO}
mha = lambda e, g: (e - ref[g]) * 1e3  # noqa: E731
T = {"n_runs": len(runs), "commits": dict(sorted(
    {c: sum(x["commit"] == c for x in runs) for c in {x["commit"] for x in runs}}.items())),
     "quantum_requests_per_run": sorted({len(x["q"]) for x in runs})}

# ---- Figure: error vs subspace dimension with per-geometry log-log fit
fig, ax = plt.subplots(figsize=(6.3, 3.0))
T["fit_error_vs_dim"] = {}
for g, (lab, col, mk) in GEO.items():
    xs, ys = [], []
    for x in runs:
        if x["r"]["geometry"] != g:
            continue
        for it in x["its"]:
            k = int(np.argmin(it["batch_energies"]))
            xs.append(it["batch_dims"][k])
            ys.append(mha(it["energy"], g))
    lx, ly = np.log10(xs), np.log10(ys)
    a, c = np.polyfit(lx, ly, 1)
    r2 = 1 - np.sum((ly - (c + a * lx)) ** 2) / np.sum((ly - ly.mean()) ** 2)
    T["fit_error_vs_dim"][g] = dict(n=len(xs), slope=round(a, 3), r2=round(r2, 3),
                                    dim_min=int(min(xs)), dim_max=int(max(xs)))
    ax.scatter(xs, ys, s=9, marker=mk, color=col, alpha=0.55, linewidths=0,
               label=f"{lab}: slope {a:.2f}, $R^2$ {r2:.2f} (n={len(xs)})")
    xx = np.logspace(lx.min(), lx.max(), 50)
    ax.plot(xx, 10 ** (c + a * np.log10(xx)), color=col, lw=1.6)
ax.axhline(1.6, color=MUTED, ls="--", lw=0.9)
ax.text(2.1e4, 1.75, "chemical accuracy 1.6 mHa", color=MUTED, fontsize=8)
ax.set_xscale("log")
ax.set_yscale("log")
ax.set_yticks([2, 5, 10, 20, 50])
ax.set_yticklabels(["2", "5", "10", "20", "50"])
ax.set_xticks([2e4, 5e4, 1e5, 2e5, 4e5])
ax.set_xticklabels(["20k", "50k", "100k", "200k", "400k"])
ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
ax.set_xlabel("subspace dimension of the lowest-energy batch [observable]")
ax.set_ylabel("energy error vs FCI (mHa) [derived]")
ax.legend(loc="upper right", fontsize=8, markerscale=1.8)
fig.savefig(FIG / "fig_error_vs_dim.pdf"); fig.savefig(FIG / "fig_error_vs_dim.png", dpi=200)
plt.close(fig)

# ---- Figure: replay vs live (v0 check, leave-one-run-out, fixed policy at each run's own settings)
rows = [r for r in json.loads((DATA / "replay_v0_81.json").read_text()) if "error" not in r]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(6.5, 2.7), gridspec_kw={"width_ratios": [1, 1.25]})
T["replay"] = {"n_runs": len(rows), "strings_ratio": {}, "core_s_ratio": {}, "jct_ratio": {}, "gain_diff_t10": {}}
for g, (lab, col, mk) in GEO.items():
    rr = [r for r in rows if r["geometry"] == g]
    med = [st.median(r["strings_ratio"][t] for r in rr) for t in range(10)]
    T["replay"]["strings_ratio"][g] = [round(m, 3) for m in med]
    d = [r["replay_gain_mha"][-1] - r["live_gain_mha"][-1] for r in rr]
    T["replay"]["gain_diff_t10"][g] = dict(median=round(st.median(d), 2), min=round(min(d), 2),
                                           max=round(max(d), 2), n=len(d))
    a1.plot(range(1, 11), med, marker=mk, color=col, lw=1.6, ms=4, label=lab)
a1.axhline(1.0, color=MUTED, ls="--", lw=0.9)
a1.set_ylim(0.6, 1.05)
a1.set_xticks(range(1, 11))
a1.set_xlabel("iteration t")
a1.set_ylabel("CI strings per batch, replay / live")
a1.legend(loc="lower left", fontsize=8)
w = 0.26
for i, k in enumerate((1, 2, 4)):
    for j, b in enumerate((500, 1000, 2000)):
        v = [r["core_s_ratio"] for r in rows if r["b"] == b and r["K"] == k]
        jv = [r["jct_ratio"] for r in rows if r["b"] == b and r["K"] == k]
        T["replay"]["core_s_ratio"][f"b={b},K={k}"] = dict(median=round(st.median(v), 2), min=min(v), max=max(v),
                                                         n=len(v))
        T["replay"]["jct_ratio"][f"b={b},K={k}"] = dict(median=round(st.median(jv), 2), n=len(jv))
        m = st.median(v)
        a2.bar(j + (i - 1) * w, m, w * 0.92, color=RAMP[i], label=f"K = {k}" if j == 0 else None)
        a2.errorbar(j + (i - 1) * w, m, yerr=[[m - min(v)], [max(v) - m]], color=INK, lw=0.8, capsize=2)
a2.axhline(1.0, color=MUTED, ls="--", lw=0.9)
a2.set_xticks(range(3))
a2.set_xticklabels(["b = 500", "b = 1000", "b = 2000"])
a2.set_ylabel("core-seconds, replay / live")
a2.grid(axis="x", visible=False)
a2.legend(loc="upper right", fontsize=8, ncol=3)
a2.set_ylim(0, 1.45)
fig.tight_layout()
fig.savefig(FIG / "fig_replay_vs_live.pdf"); fig.savefig(FIG / "fig_replay_vs_live.png", dpi=200)
plt.close(fig)

# ---- Table: effect of shot count on accuracy and cost (9 runs per cell, medians)
T["shots"] = {}
for g in GEO:
    for s in (20000, 50000, 100000):
        xs = [x for x in runs if x["r"]["geometry"] == g and x["r"]["shots"] == s]
        T["shots"][f"{g},{s}"] = dict(
            n=len(xs), median_err_t10=round(st.median(mha(x["its"][-1]["best_energy"], g) for x in xs), 2),
            min_err_t10=round(min(mha(x["its"][-1]["best_energy"], g) for x in xs), 2),
            median_core_s=round(st.median(sum(i["core_seconds"] for i in x["its"]) for x in xs), 1),
            median_dim_t10=int(st.median(max(x["its"][-1]["batch_dims"]) for x in xs)),
            qpu_modeled_s=sorted({round(sum(q["service_s"] for q in x["q"]), 3) for x in xs}))
(DATA / "tables.json").write_text(json.dumps(T, indent=1, ensure_ascii=False))
print(json.dumps(T, indent=1, ensure_ascii=False))
