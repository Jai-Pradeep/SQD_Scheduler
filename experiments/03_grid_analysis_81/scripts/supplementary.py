"""Supplementary descriptive analysis of grid_v1 (81 runs). Offline: reads committed telemetry; no SQD solve.

    PYTHONPATH=. python results/sqd_analysis_81/scripts/supplementary.py data/n2_631g_fc/telemetry/grid_v1 \
        results/sqd_analysis_81/supplementary

Errors vs the exact reference come only through qcs.eval (qcs.eval.headroom.load_grid -> qcs.eval.metrics). Everything
else uses telemetry fields directly. Labels: [measured] classical time and core-seconds (perf_counter), [modeled] QPU
time, [derived] errors and fits, [observable] dims, strings, energies.
"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from qcs.eval.headroom import load_grid  # noqa: E402

G_DIR, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)

GEOS = ["N2_1.00", "N2_1.30", "N2_2.00"]
GEO_LABEL = {"N2_1.00": "1.00 Å", "N2_1.30": "1.30 Å", "N2_2.00": "2.00 Å"}
GEO_COLOR = {"N2_1.00": "#257de0", "N2_1.30": "#f47230", "N2_2.00": "#00b894"}  # validated categorical slots 1-3
GEO_MARK = {"N2_1.00": "o", "N2_1.30": "s", "N2_2.00": "^"}
ORD = ["#84b9f3", "#257de0", "#0f4a96"]  # validated ordinal blue ramp (light -> dark)
LEVELS = {"shots": [20000, 50000, 100000], "b": [500, 1000, 2000], "K": [1, 2, 4]}
LEVEL_LABEL = {"shots": lambda v: f"{v // 1000}k", "b": str, "K": str}
FACTOR_TITLE = {"shots": "shots", "b": "samples per batch b", "K": "batches K"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
STANDBY_GAP_S = 60.0
ANOMALY_TOL = 0.25

plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "lines.linewidth": 2,
                     "legend.frameon": False, "savefig.dpi": 200, "savefig.bbox": "tight"})
R = {}  # all numbers written to supplementary.json


def q(xs):
    xs = sorted(xs)
    return dict(n=len(xs), min=xs[0], median=st.median(xs), max=xs[-1]) if xs else dict(n=0)


# ---------------------------------------------------------------------------------------------- load
points, runs, index, failed, manifest = load_grid(G_DIR)  # errors computed in qcs.eval
idx = {x["run_id"]: x for x in index}
tele = {}
for rdir in sorted((G_DIR / "runs").iterdir()):
    cfg = json.loads((rdir / "config.json").read_text())
    summ = json.loads((rdir / "summary.json").read_text())
    ev = [json.loads(l) for l in (rdir / "telemetry.jsonl").read_text().splitlines() if l.strip()]
    tele[rdir.name] = dict(cfg=cfg, summ=summ, its=[e for e in ev if e["type"] == "iteration"],
                           quantum=[e for e in ev if e["type"] == "quantum"])
by_run = defaultdict(list)
for p in points:
    by_run[(p["geometry"], p["shots"], p["b"], p["K"])].append(p)
for v in by_run.values():
    v.sort(key=lambda p: p["t"])


def run_id(g, s, b, k):
    return f"{g}_s{s}_b{b}_K{k}_p1_seed11"


# ---------------------------------------------------------------------------------------------- A. dataset checks
problems = []
expected = {run_id(g, s, b, k) for g in GEOS for s in LEVELS["shots"] for b in LEVELS["b"] for k in LEVELS["K"]}
if set(tele) != expected:
    problems.append(f"run set differs: missing {sorted(expected - set(tele))}, extra {sorted(set(tele) - expected)}")
for name, t in tele.items():
    r = t["cfg"]["run"]
    if run_id(r["geometry"], r["shots"], r["samples_per_batch"], r["num_batches"]) != name:
        problems.append(f"{name}: config does not match folder name")
    if len(t["its"]) != 10 or t["summ"]["jobs"][0]["iterations"] != 10:
        problems.append(f"{name}: not 10 iterations")
    if [i["iteration"] for i in t["its"]] != list(range(10)):
        problems.append(f"{name}: iteration indices not 0..9")
    if any(len(i["batch_dims"]) != r["num_batches"] for i in t["its"]):
        problems.append(f"{name}: batch count differs from K")
    if name not in idx or idx[name]["status"] != "ok":
        problems.append(f"{name}: index entry missing or not ok")
    if abs(t["its"][-1]["best_energy"] - idx[name]["best_energy"]) > 1e-9:
        problems.append(f"{name}: index best_energy differs from telemetry")
    if abs(sum(i["core_seconds"] for i in t["its"]) - t["summ"]["jobs"][0]["core_seconds"]) > 1e-6:
        problems.append(f"{name}: summary core_seconds differs from telemetry sum")
code = defaultdict(int)
for t in tele.values():
    code[t["cfg"]["git"]["commit"][:7] + ("-dirty" if t["cfg"]["git"]["dirty"] else "")] += 1
R["dataset"] = dict(runs=len(tele), index_lines=len(index), failed=len(failed), points=len(points),
                    code_per_run=dict(code), problems=problems)

# ---------------------------------------------------------------------------------------------- B. error by geometry
final = {k: v[-1] for k, v in by_run.items()}
R["final_error_by_geometry"] = {}
for g in GEOS:
    fe = [p["err_mha"] for k, p in final.items() if k[0] == g]
    e1 = [v[0]["err_mha"] for k, v in by_run.items() if k[0] == g]
    best = min((p for k, p in final.items() if k[0] == g), key=lambda p: p["err_mha"])
    R["final_error_by_geometry"][g] = dict(
        t10=q(fe), t1=q(e1), best=dict(err=best["err_mha"], shots=best["shots"], b=best["b"], K=best["K"],
                                       core_s=best["core_s"]),
        runs_below_1p6=sum(e <= 1.6 for e in fe))

# ---------------------------------------------------------------------------------------------- C. factor effects
R["factor_effects_t10"] = {}
for g in GEOS:
    R["factor_effects_t10"][g] = {}
    for f in ("shots", "b", "K"):
        lv = {}
        for v in LEVELS[f]:
            errs = [p["err_mha"] for k, p in final.items() if k[0] == g and p[f] == v]
            lv[str(v)] = dict(n=len(errs), median=st.median(errs), min=min(errs), max=max(errs))
        meds = [x["median"] for x in lv.values()]
        R["factor_effects_t10"][g][f] = dict(levels=lv, median_range=max(meds) - min(meds))

# paired effect of K (same g, shots, b): error and core-s at t=10, K vs K=1
pk = defaultdict(list)
for (g, s, b, k), p in final.items():
    if k == 1:
        continue
    base = final[(g, s, b, 1)]
    pk[(g, k)].append(dict(d_err=p["err_mha"] - base["err_mha"], cost_ratio=p["core_s"] / base["core_s"]))
R["paired_K_vs_K1_t10"] = {f"{g} K={k}": dict(n=len(v), d_err=q([x["d_err"] for x in v]),
                                               cost_ratio=q([x["cost_ratio"] for x in v]),
                                               better=sum(x["d_err"] < 0 for x in v))
                            for (g, k), v in sorted(pk.items())}

# b saturation: distinct strings at iteration 0 for K=1, by b at fixed (g, shots)
sat = {}
for g in GEOS:
    for s in LEVELS["shots"]:
        sat[f"{g} {s // 1000}k"] = {str(b): tele[run_id(g, s, b, 1)]["its"][0]["batch_strings"][0]
                                    for b in LEVELS["b"]}
R["strings_it0_K1"] = sat

# ---------------------------------------------------------------------------------------------- D. iterations
R["iterations"] = {}
gain_rows = []
for g in GEOS:
    share_after5, t90s, first_gain_share = [], [], []
    by_t_gain_per_cs = defaultdict(list)
    for k, v in by_run.items():
        if k[0] != g:
            continue
        tot = v[0]["energy"] - v[-1]["energy"]
        if tot > 0:
            share_after5.append((v[4]["energy"] - v[-1]["energy"]) / tot)
            first_gain_share.append((v[0]["energy"] - v[1]["energy"]) / tot)
            t90s.append(next(p["t"] for p in v if v[0]["energy"] - p["energy"] >= 0.9 * tot))
        for i in range(1, 10):
            gain = (v[i - 1]["energy"] - v[i]["energy"]) * 1e3
            cs = v[i]["core_s"] - v[i - 1]["core_s"]
            by_t_gain_per_cs[v[i]["t"]].append(gain / cs)
            gain_rows.append(dict(g=g, t=v[i]["t"], gain=gain, cs=cs))
    med = {t: st.median(x) for t, x in sorted(by_t_gain_per_cs.items())}
    R["iterations"][g] = dict(
        runs=len(share_after5), share_of_gain_after_t5=q(share_after5), t90=q(t90s),
        share_of_gain_t1_to_t2=q(first_gain_share),
        median_gain_per_core_s_mha=med,
        decay_t2_over_t10=med[2] / med[10] if med[10] > 0 else None)
R["iterations_all"] = dict(zero_gain_iterations=sum(r["gain"] <= 1e-9 for r in gain_rows),
                           total_iterations_after_first=len(gain_rows))

# ---------------------------------------------------------------------------------------------- E. cost
cost = defaultdict(lambda: defaultdict(list))
for name, t in tele.items():
    r = t["cfg"]["run"]
    key = (r["samples_per_batch"], r["num_batches"])
    for it in t["its"]:
        cost[key]["wall"].append(it["classical_wall_s"])
        cost[key]["core"].append(it["core_seconds"])
        cost[key]["prep_share"].append(it["prep_s"] / it["classical_wall_s"])
    cost[key]["jct"].append(t["summ"]["jobs"][0]["jct_s"])
    cost[key]["run_core"].append(t["summ"]["jobs"][0]["core_seconds"])
    cost[key]["qpu"].append(sum(x["service_s"] for x in t["quantum"]))
R["cost_by_b_K"] = {f"b={b},K={k}": {m: q(v) for m, v in d.items()} for (b, k), d in sorted(cost.items())}
qpu = [sum(x["service_s"] for x in t["quantum"]) for t in tele.values()]
jct = [t["summ"]["jobs"][0]["jct_s"] for t in tele.values()]
R["qpu_modeled_share_of_jct"] = q([a / b for a, b in zip(qpu, jct)])
R["run_core_s_total"] = q([t["summ"]["jobs"][0]["core_seconds"] for t in tele.values()])

# ---------------------------------------------------------------------------------------------- F. duplicates
dup = defaultdict(lambda: [0, 0, 0.0, 0.0, 0.0])  # n_its, n_its_with_dup, core_s, dup_core_s, loser_core_s
for name, t in tele.items():
    r = t["cfg"]["run"]
    K = r["num_batches"]
    if K == 1:
        continue
    for it in t["its"]:
        sig = {(d, round(e, 10)) for d, e in zip(it["batch_dims"], it["batch_energies"])}
        u = len(sig)
        tb = "t=1" if it["iteration"] == 0 else ("t=2" if it["iteration"] == 1 else "t>=3")
        for key in [(r["geometry"], r["shots"], r["samples_per_batch"], tb), ("all", 0, 0, tb), ("all", 0, 0, "all")]:
            a = dup[key]
            a[0] += 1
            a[1] += u < K
            a[2] += it["core_seconds"]
            a[3] += it["core_seconds"] * (K - u) / K
            a[4] += it["core_seconds"] * (K - 1) / K
R["duplicates"] = {" ".join(map(str, k)): dict(iterations=a[0], with_duplicate=a[1], core_s=a[2], duplicate_core_s=a[3],
                                                duplicate_share=a[3] / a[2], losing_batch_share=a[4] / a[2])
                   for k, a in sorted(dup.items(), key=lambda kv: str(kv[0]))}

# ---------------------------------------------------------------------------------------------- G. timing quality
standby = {}
for name, t in tele.items():
    w, j = idx[name]["wall_s"], t["summ"]["jobs"][0]["jct_s"]
    if w - j > STANDBY_GAP_S:
        standby[name] = dict(wall_s=w, jct_s=j, gap_s=w - j)
anomaly = {}
for name, t in tele.items():
    d = np.array([x for it in t["its"] for x in it["batch_dims"]], float)
    s = np.array([x for it in t["its"] for x in it["batch_solve_s"]], float)
    a, c = np.polyfit(np.log(d), np.log(s), 1)
    ratio = s / np.exp(c + a * np.log(d))
    bad = np.abs(ratio - 1) > ANOMALY_TOL
    if bad.any():
        anomaly[name] = dict(n_solves=int(len(s)), n_off=int(bad.sum()), worst_ratio=float(ratio[np.argmax(np.abs(ratio - 1))]))
R["standby_runs"] = standby
R["timing_anomaly_runs"] = anomaly
R["standby_and_anomaly_overlap"] = sorted(set(standby) & set(anomaly))


def per_iter_cost(exclude):
    out = {}
    for (b, k) in sorted(cost):
        c = [it["core_seconds"] for n, t in tele.items() if n not in exclude
             and (t["cfg"]["run"]["samples_per_batch"], t["cfg"]["run"]["num_batches"]) == (b, k) for it in t["its"]]
        out[f"b={b},K={k}"] = dict(n=len(c), median=st.median(c))
    return out


def alpha_fit(exclude):
    d, s = [], []
    for n, t in tele.items():
        if n in exclude:
            continue
        for it in t["its"]:
            d += it["batch_dims"]
            s += it["batch_solve_s"]
    a, c = np.polyfit(np.log(d), np.log(s), 1)
    pred = c + a * np.log(d)
    r2 = 1 - np.sum((np.log(s) - pred) ** 2) / np.sum((np.log(s) - np.mean(np.log(s))) ** 2)
    return dict(n_solves=len(s), alpha=float(a), r2=float(r2))


R["sensitivity_timing"] = {
    label: dict(excluded=len(ex), per_iteration_core_s=per_iter_cost(ex), solve_time_fit=alpha_fit(ex))
    for label, ex in (("all 81 runs", set()), ("without 15 standby runs", set(standby)),
                      ("without anomaly runs", set(anomaly)), ("without both", set(standby) | set(anomaly)))}

# ---------------------------------------------------------------------------------------------- figures
def caption(fig, text):
    fig.text(0.0, -0.02, text, ha="left", va="top", fontsize=7.5, color=INK2, wrap=True)


# F1: final error by geometry, all 27 runs per geometry, with factor levels as small multiples
fig, axes = plt.subplots(3, 3, figsize=(9.5, 7.6), sharey="row")
for i, g in enumerate(GEOS):
    for j, f in enumerate(("shots", "b", "K")):
        ax = axes[i, j]
        for li, v in enumerate(LEVELS[f]):
            errs = [p["err_mha"] for k, p in final.items() if k[0] == g and p[f] == v]
            x = np.full(len(errs), li) + np.linspace(-0.18, 0.18, len(errs))
            ax.scatter(x, errs, s=22, color=ORD[li], edgecolor="white", linewidth=0.8, zorder=3,
                       marker=GEO_MARK[g])
            ax.plot([li - 0.28, li + 0.28], [st.median(errs)] * 2, color=INK, linewidth=1.6, zorder=4)
        ax.set_xticks(range(3), [LEVEL_LABEL[f](v) for v in LEVELS[f]])
        if i == 2:
            ax.set_xlabel(FACTOR_TITLE[f])
        if j == 0:
            ax.set_ylabel(f"{GEO_LABEL[g]}\nerror at t=10 (mHa)")
        ax.grid(axis="x", visible=False)
fig.suptitle("Final energy error vs FCI by setting (each dot = one run; bar = median of 9 runs)", color=INK, fontsize=10)
caption(fig, "grid_v1, 81 runs (27 per geometry), seed 11, error after 10 iterations [derived, vs FCI]. Each panel "
             "groups the same 27 runs of one geometry by one factor (9 runs per level, the other two factors vary). "
             "Note the y-scale differs by row.")
fig.tight_layout()
fig.savefig(OUT / "fig1_final_error_by_setting.png")
plt.close(fig)

# F2: median error vs iteration, per geometry, normalised and absolute
fig, axes = plt.subplots(1, 2, figsize=(9.5, 3.6))
for g in GEOS:
    curves = [v for k, v in by_run.items() if k[0] == g]
    med = [st.median(v[t]["err_mha"] for v in curves) for t in range(10)]
    lo = [np.percentile([v[t]["err_mha"] for v in curves], 10) for t in range(10)]
    hi = [np.percentile([v[t]["err_mha"] for v in curves], 90) for t in range(10)]
    ts = range(1, 11)
    axes[0].plot(ts, med, color=GEO_COLOR[g], marker=GEO_MARK[g], markersize=5, label=GEO_LABEL[g])
    axes[0].fill_between(ts, lo, hi, color=GEO_COLOR[g], alpha=0.12, linewidth=0)
    gpc = R["iterations"][g]["median_gain_per_core_s_mha"]
    axes[1].plot(list(gpc), [max(v, 1e-5) for v in gpc.values()], color=GEO_COLOR[g], marker=GEO_MARK[g],
                 markersize=5, label=GEO_LABEL[g])
axes[0].set_xlabel("iteration t")
axes[0].set_ylabel("error vs FCI (mHa)")
axes[0].set_yscale("log")
axes[0].set_title("Median error (band: 10th-90th percentile, 27 runs each)", fontsize=9, color=INK)
axes[1].set_xlabel("iteration t")
axes[1].set_ylabel("median improvement per core-second\n(mHa / core-s, log scale)")
axes[1].set_yscale("log")
axes[1].set_title("Diminishing returns (zero gains floored at 1e-5)", fontsize=9, color=INK)
for ax in axes:
    ax.legend(fontsize=8)
    ax.set_xticks(range(1, 11))
caption(fig, "Left: error [derived] after each iteration, median over the 27 runs of each geometry. Right: improvement "
             "of the job's own best energy at iteration t [observable, no reference] divided by that iteration's "
             "core-seconds [measured], median over 27 runs per geometry and iteration.")
fig.tight_layout()
fig.savefig(OUT / "fig2_iterations_and_diminishing_returns.png")
plt.close(fig)

# F3: cost per iteration by (b, K) - core-s and wall, medians with IQR whiskers
fig, axes = plt.subplots(1, 2, figsize=(9.5, 3.5))
for ax, m, lab in ((axes[0], "core", "core-seconds per iteration [measured]"),
                   (axes[1], "wall", "wall time per iteration, s [measured]")):
    for ki, k in enumerate(LEVELS["K"]):
        xs = np.arange(3) + (ki - 1) * 0.26
        meds = [st.median(cost[(b, k)][m]) for b in LEVELS["b"]]
        q1 = [np.percentile(cost[(b, k)][m], 25) for b in LEVELS["b"]]
        q3 = [np.percentile(cost[(b, k)][m], 75) for b in LEVELS["b"]]
        ax.bar(xs, meds, width=0.24, color=ORD[ki], label=f"K = {k}", edgecolor="white", linewidth=1)
        ax.errorbar(xs, meds, yerr=[np.subtract(meds, q1), np.subtract(q3, meds)], fmt="none", ecolor=INK,
                    elinewidth=1, capsize=2)
    ax.set_xticks(range(3), [f"b = {b}" for b in LEVELS["b"]])
    ax.set_ylabel(lab)
    ax.grid(axis="x", visible=False)
    ax.legend(fontsize=8)
caption(fig, "Median over 90 iterations per bar (3 geometries x 3 shot levels x 10 iterations); whiskers: "
             "interquartile range. K batches run concurrently on K cores (1 thread each), so core-seconds grow ~K-fold "
             "while wall time grows far less. Classical times only; QPU time is modeled separately.")
fig.tight_layout()
fig.savefig(OUT / "fig3_cost_per_iteration_by_b_K.png")
plt.close(fig)

# F4: duplicate share by shots x b (K>1), and at t=1 vs later
fig, ax = plt.subplots(figsize=(6.5, 3.4))
for si, s in enumerate(LEVELS["shots"]):
    xs = np.arange(3) + (si - 1) * 0.26
    vals = []
    for b in LEVELS["b"]:
        a = [dup[(g, s, b, tb)] for g in GEOS for tb in ("t=1", "t=2", "t>=3")]
        vals.append(100 * sum(x[3] for x in a) / sum(x[2] for x in a))
    ax.bar(xs, vals, width=0.24, color=ORD[si], label=f"{s // 1000}k shots", edgecolor="white", linewidth=1)
ax.set_xticks(range(3), [f"b = {b}" for b in LEVELS["b"]])
ax.set_ylabel("core-seconds spent on duplicate\nbatches (% of K>1 core-s)")
ax.grid(axis="x", visible=False)
ax.legend(fontsize=8)
caption(fig, "K > 1 runs only (54 runs, 540 iterations). A batch counts as a duplicate when another batch of the same "
             "iteration has the same subspace dimension and the same energy (to 1e-10 Ha); string sets are not logged, "
             "so this is inferred. Duplicate core-s = iteration core-s x (K - distinct batches) / K.")
fig.tight_layout()
fig.savefig(OUT / "fig4_duplicate_batches.png")
plt.close(fig)

# F5: error vs cost (all configurations incl. t), per geometry, log-log
fig, ax = plt.subplots(figsize=(6.8, 4.2))
for g in GEOS:
    ps = [p for p in points if p["geometry"] == g]
    ax.scatter([p["core_s"] for p in ps], [p["err_mha"] for p in ps], s=9, color=GEO_COLOR[g], alpha=0.45,
               marker=GEO_MARK[g], linewidth=0, label=f"{GEO_LABEL[g]} (270 points)")
ax.set_xscale("log")
ax.set_yscale("log")
ax.set_xlabel("cumulative core-seconds [measured]")
ax.set_ylabel("error vs FCI (mHa) [derived]")
ax.axhline(1.6, color=INK2, linewidth=1, linestyle="--")
ax.text(ax.get_xlim()[0] * 1.1, 1.75, "chemical accuracy 1.6 mHa (never reached)", fontsize=7.5, color=INK2)
ax.legend(fontsize=8, loc="upper right")
caption(fig, "Every (run, iteration) of grid_v1: 81 runs x 10 iterations = 810 points. Costs are classical only.")
fig.tight_layout()
fig.savefig(OUT / "fig5_error_vs_core_seconds.png")
plt.close(fig)

(OUT / "supplementary.json").write_text(json.dumps(R, indent=1, default=float))
print(json.dumps(dict(dataset=R["dataset"], standby=len(standby), anomalies=sorted(anomaly)), indent=1))
