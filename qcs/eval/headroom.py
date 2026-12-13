"""Headroom analysis of an error-vs-cost grid (scripts/error_cost_grid.py output).

STATUS: written by Dev A (Jai, with Claude Code) for the grid_v1 analysis, 2026-12-12/13. NOT yet reviewed by
Dev B, who owns qcs/eval (docs/ARCHITECTURE.md). Results from this module are analysis outputs, not reviewed code.

  python -m qcs.eval.headroom data/n2_631g_fc/telemetry/grid_v1 --out docs/results/headroom_grid_v1

Works on a partial grid (it says PRELIMINARY and lists coverage). Lives in qcs/eval because it reads reference
energies; nothing here feeds back into a policy.

A "configuration" is (shots, samples_per_batch b, num_batches K, iterations t). One grid run with 10 iterations
gives the configurations t = 1..10 for its (shots, b, K): the fixed policy with iterations=t would have produced
exactly the same first t iteration records (same seed, same RNG order). Wall-clock numbers of that prefix are
the measured ones from the longer run.

Labels used in the outputs:
  [measured]  classical wall clock / core-seconds / peak memory measured during the runs
  [modeled]   QPU time from the modeled QPU (overhead + shots * per_shot_s)
  [derived]   computed from the above (errors vs reference, headroom, frontiers); not an extrapolation
Nothing in this module extrapolates beyond the configurations that were actually run.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import time
from collections import defaultdict
from pathlib import Path
from statistics import median

from qcs.eval.metrics import CHEMICAL_ACCURACY_MHA, reference_energy

TARGETS_MHA = [1.6, 2.0, 3.0, 4.0, 5.0, 7.5, 10.0, 15.0, 20.0, 30.0, 50.0]
COLORS = ["#257de0", "#f47230", "#00b894"]  # categorical slots 1-3 (validated); identity also by marker + legend
MARKERS = ["o", "s", "^"]
TUTORIAL_DEFAULT = dict(shots=100_000, b=1000, K=2, t=5)  # IBM SQD tutorial settings


# ---------------------------------------------------------------------------------------------- loading
def load_grid(grid_dir: Path):
    grid_dir = Path(grid_dir)
    points, runs = [], []
    for rdir in sorted((grid_dir / "runs").iterdir()):
        if rdir.name.startswith(".") or not (rdir / "summary.json").exists():
            continue
        cfg = json.loads((rdir / "config.json").read_text())
        summ = json.loads((rdir / "summary.json").read_text())["jobs"][0]
        r = cfg["run"]
        e_ref = reference_energy(cfg["problem"], r["geometry"])
        if e_ref is None:
            raise SystemExit(f"no reference for {cfg['problem']}/{r['geometry']}")
        events = [json.loads(l) for l in (rdir / "telemetry.jsonl").read_text().splitlines() if l.strip()]
        its = [e for e in events if e["type"] == "iteration"]
        qpu_s = sum(e["service_s"] for e in events if e["type"] == "quantum")
        arrival = next((e["t"] for e in events if e["type"] == "arrival"), 0.0)
        core = wall = 0.0
        peak = 0.0
        for k, it in enumerate(its, 1):
            core += it["core_seconds"]
            wall += it["classical_wall_s"]
            peak = max([peak] + it["batch_peak_mem_mb"])
            points.append(dict(
                geometry=r["geometry"], shots=r["shots"], b=r["samples_per_batch"], K=r["num_batches"],
                p=r["threads_per_batch"], seed=r["seed"], t=k,
                err_mha=(it["best_energy"] - e_ref) * 1e3,
                energy=it["best_energy"],  # observable (no reference): what an online policy can see
                batch_spread_mha=(max(it["batch_energies"]) - min(it["batch_energies"])) * 1e3,
                run_stop=summ["stop_reason"],
                core_s=core, classical_wall_s=wall, qpu_s=qpu_s, time_to_result_s=it["t_end"] - arrival,
                peak_mem_mb=peak, max_dim=max(it["batch_dims"]), n_strings=max(it["batch_strings"]),
                iter_wall_s=it["classical_wall_s"], valid_fraction=it["n_valid_fraction"],
                n_unique_bitstrings=it["n_unique_bitstrings"]))
        runs.append(dict(run_id=r["run_id"], geometry=r["geometry"], shots=r["shots"], b=r["samples_per_batch"],
                         K=r["num_batches"], iterations=len(its), stop_reason=summ["stop_reason"],
                         final_err_mha=points[-1]["err_mha"] if its else None))
    index = []
    if (grid_dir / "index.jsonl").exists():
        index = [json.loads(l) for l in (grid_dir / "index.jsonl").read_text().splitlines() if l.strip()]
    failed = []
    if (grid_dir / "failed").exists():
        for f in sorted((grid_dir / "failed").iterdir()):
            err = (f / "error.txt").read_text().strip().splitlines() if (f / "error.txt").exists() else ["?"]
            failed.append(dict(name=f.name, error=err[-1]))
    manifest = json.loads((grid_dir / "manifest.json").read_text())
    return points, runs, index, failed, manifest


# ---------------------------------------------------------------------------------------------- analysis
def cfg_key(p):
    return (p["shots"], p["b"], p["K"], p["t"])


def fmt_cfg(c):
    s, b, k, t = c
    return f"{s // 1000}k shots, b={b}, K={k}, t={t}"


METRICS = {  # name -> (function of point, label)
    "core_s": (lambda p: p["core_s"], "core-seconds [measured]"),
    "qpu_s": (lambda p: p["qpu_s"], "QPU-seconds [modeled]"),
    "time_to_result_s": (lambda p: p["time_to_result_s"],
                         "time to result, s [measured wall; includes modeled QPU service waited in real time]"),
    "combined_l100": (lambda p: p["core_s"] + 100 * p["qpu_s"],
                      "core-s + 100 x QPU-s [measured + modeled; weight 100 is an assumption]"),
}


def by_geometry(points):
    g = defaultdict(dict)
    for p in points:
        g[p["geometry"]][cfg_key(p)] = p
    return dict(sorted(g.items()))


def pareto(pts, metric):
    f = METRICS[metric][0]
    out, best = [], math.inf
    for p in sorted(pts, key=lambda p: (f(p), p["err_mha"])):
        if p["err_mha"] < best:
            out.append(p)
            best = p["err_mha"]
    return out


def headroom(G, metric, target):
    """Oracle (per geometry) vs best shared fixed configuration (same config on every geometry), in-sample."""
    f = METRICS[metric][0]
    geoms = list(G)
    oracle = {}
    for g in geoms:
        feas = [p for p in G[g].values() if p["err_mha"] <= target]
        if not feas:
            return None
        oracle[g] = min(feas, key=f)
    common = set.intersection(*(set(G[g]) for g in geoms))
    shared = [c for c in common if all(G[g][c]["err_mha"] <= target for g in geoms)]
    if not shared:
        return dict(target=target, metric=metric, oracle=oracle, shared=None)
    best = min(shared, key=lambda c: sum(f(G[g][c]) for g in geoms))
    oc = sum(f(oracle[g]) for g in geoms)
    fc = sum(f(G[g][best]) for g in geoms)
    # leave-one-geometry-out: choose the shared config on the other geometries, apply it to the held one
    loo = {}
    for h in geoms:
        rest = [g for g in geoms if g != h]
        cand = [c for c in common if all(G[g][c]["err_mha"] <= target for g in rest)]
        if not cand:
            loo[h] = None
            continue
        c = min(cand, key=lambda c: sum(f(G[g][c]) for g in rest))
        p = G[h][c]
        loo[h] = dict(cfg=c, met=p["err_mha"] <= target, err=p["err_mha"], cost=f(p), oracle_cost=f(oracle[h]))
    return dict(target=target, metric=metric, oracle=oracle, shared=best, n_shared_feasible=len(shared),
                oracle_cost=oc, fixed_cost=fc, headroom=1 - oc / fc,
                per_geom={g: (f(oracle[g]), f(G[g][best])) for g in geoms}, loo=loo)


def run_curves(points):
    """(geometry, shots, b, K) -> that run's points ordered by iteration."""
    c = defaultdict(list)
    for p in points:
        c[(p["geometry"], p["shots"], p["b"], p["K"])].append(p)
    for v in c.values():
        v.sort(key=lambda p: p["t"])
    return dict(c)


STOP_DELTAS_MHA = [0.1, 0.3, 1.0, 3.0]
STOP_PATIENCE = 2


def observable_stop(curve, delta_mha, patience=STOP_PATIENCE):
    """Telemetry-only stopping rule. Sees ONLY the job's own best energy per iteration (never the reference):
    stop after `patience` consecutive iterations that each lower the best energy by less than delta_mha.
    Returns (point at which the job stops, whether the rule fired). If it never fires, the job runs to the
    grid's iteration cap (10), which acts as the policy's budget cap."""
    run = 0
    for i in range(1, len(curve)):
        gain = (curve[i - 1]["energy"] - curve[i]["energy"]) * 1e3
        run = run + 1 if gain < delta_mha else 0
        if run >= patience:
            return curve[i], True
    return curve[-1], False


def shared_with_stopping(curves, geoms, metric, target):
    """Tier 3: one shared (shots, b, K, delta) for all geometries; each job stops by the observable rule.
    Chosen in-sample (cheapest total cost meeting the target on every geometry), like the shared fixed tier."""
    f = METRICS[metric][0]
    settings = {k[1:] for k in curves}
    best = None
    for sbk in settings:
        for d in STOP_DELTAS_MHA:
            picks = {}
            for g in geoms:
                c = curves.get((g, *sbk))
                if not c:
                    break
                p, fired = observable_stop(c, d)
                if not fired and c[-1]["run_stop"] == "timeout":
                    break  # truncated run: where the rule would stop is unknown
                if p["err_mha"] > target:
                    break
                picks[g] = p
            else:
                cost = sum(f(p) for p in picks.values())
                if best is None or cost < best[0]:
                    best = (cost, (*sbk, d), picks)
    return best


def plateau_rows(curves):
    rows = []
    for (g, s, b, k), c in sorted(curves.items()):
        if len(c) < 6:
            continue
        e = [p["err_mha"] for p in c]  # same differences as observed energies (reference is a constant)
        total = e[0] - e[-1]
        after5 = e[4] - e[-1]
        t90 = next((p["t"] for p in c if e[0] - p["err_mha"] >= 0.9 * total), c[-1]["t"]) if total > 0 else 1
        late = max(e[i - 1] - e[i] for i in range(5, len(e)))
        rows.append(dict(geometry=g, shots=s, b=b, K=k, iterations=len(c), err_t1=e[0], err_t5=e[4],
                         err_last=e[-1], gain_t1_to_last=total, gain_after_t5=after5,
                         frac_gain_after_t5=after5 / total if total > 0 else 0.0, t90=t90,
                         max_single_step_after_t5=late, truncated=c[-1]["run_stop"] == "timeout"))
    return rows


def stop_rule_diagnostics(curves):
    """For each delta: where the observable rule stops and how much (observable) improvement was still to come
    within the recorded window. Remaining gain = E_stop - E_last, a difference of the job's own energies."""
    rows = []
    complete = {k: c for k, c in curves.items() if c[-1]["run_stop"] != "timeout" and len(c) >= 6}
    for d in STOP_DELTAS_MHA:
        stops, rem, fired = [], [], 0
        for c in complete.values():
            p, f = observable_stop(c, d)
            fired += f
            stops.append(p["t"])
            rem.append((p["energy"] - c[-1]["energy"]) * 1e3)
        if stops:
            rows.append(dict(delta_mha=d, runs=len(stops), fired=fired, median_stop_t=median(stops),
                             median_remaining_mha=median(rem), max_remaining_mha=max(rem),
                             premature_gt1mha=sum(r > 1.0 for r in rem)))
    return rows


def signal_rows(curves):
    """Candidate observable stopping signals at iteration t (2 <= t <= last-2) and the observable remaining gain."""
    rows = []
    for (g, s, b, k), c in curves.items():
        if c[-1]["run_stop"] == "timeout" or len(c) < 6:
            continue
        last = c[-1]["energy"]
        for i in range(1, len(c) - 2):
            g_t = (c[i - 1]["energy"] - c[i]["energy"]) * 1e3
            g_prev = (c[i - 2]["energy"] - c[i - 1]["energy"]) * 1e3 if i >= 2 else None
            r = min(max(g_t / g_prev, 0.0), 0.95) if g_prev and g_prev > 0 else 0.0
            rows.append(dict(
                geometry=g, shots=s, b=b, K=k, t=c[i]["t"],
                remaining_mha=(c[i]["energy"] - last) * 1e3,
                last_gain_mha=g_t,
                dim_growth=(c[i]["max_dim"] - c[i - 1]["max_dim"]) / c[i - 1]["max_dim"],
                batch_spread_mha=c[i]["batch_spread_mha"] if k > 1 else None,
                predicted_remaining_mha=g_t * r / (1 - r)))
    return rows


def signal_scores(rows, signals=("last_gain_mha", "dim_growth", "batch_spread_mha", "predicted_remaining_mha")):
    from scipy.stats import mannwhitneyu, spearmanr
    out = []
    for sname in signals:
        rs = [r for r in rows if r[sname] is not None]
        if len(rs) < 8:
            continue
        x = [r[sname] for r in rs]
        y = [r["remaining_mha"] for r in rs]
        rho = spearmanr(x, y).statistic
        within = []  # same iteration t only: removes the trend that remaining gain shrinks with t by construction
        for t in sorted({r["t"] for r in rs}):
            xt = [r[sname] for r in rs if r["t"] == t]
            yt = [r["remaining_mha"] for r in rs if r["t"] == t]
            if len(xt) >= 5 and len(set(xt)) > 1 and len(set(yt)) > 1:
                within.append(spearmanr(xt, yt).statistic)
        pos = [r[sname] for r in rs if r["remaining_mha"] > 1.0]
        neg = [r[sname] for r in rs if r["remaining_mha"] <= 1.0]
        auc = (mannwhitneyu(pos, neg).statistic / (len(pos) * len(neg))) if pos and neg else float("nan")
        out.append(dict(signal=sname, n_points=len(rs), n_runs=len({(r["geometry"], r["shots"], r["b"], r["K"])
                                                                    for r in rs}),
                        spearman_vs_remaining=rho, spearman_within_t_median=median(within) if within else None,
                        n_t_groups=len(within), auc_remaining_gt_1mha=auc, n_remaining_gt_1mha=len(pos)))
    return out


def sensitivity_rows(points, curves):
    """Per geometry: spread of mean error across levels of each factor (at the last common iteration), and the
    gain from iterating (t=1 -> last)."""
    rows = []
    for g in sorted({p["geometry"] for p in points}):
        cs = {k: c for k, c in curves.items() if k[0] == g and c[-1]["run_stop"] != "timeout"}
        if not cs:
            continue
        tmax = min(len(c) for c in cs.values())
        fin = [(k, c[tmax - 1]["err_mha"]) for k, c in cs.items()]
        row = dict(geometry=g, runs=len(cs), at_t=tmax)
        for name, idx in (("shots", 1), ("b", 2), ("K", 3)):
            lv = defaultdict(list)
            for k, e in fin:
                lv[k[idx]].append(e)
            means = {v: sum(es) / len(es) for v, es in lv.items()}
            row[f"{name}_levels"] = len(means)
            row[f"{name}_effect_mha"] = (max(means.values()) - min(means.values())) if len(means) > 1 else None
            row[f"{name}_best_level"] = min(means, key=means.get)
        row["iteration_gain_median_mha"] = median(c[0]["err_mha"] - c[tmax - 1]["err_mha"] for c in cs.values())
        row["best_err_mha"] = min(e for _, e in fin)
        row["worst_err_mha"] = max(e for _, e in fin)
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------------------------- outputs
def write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def _plain_log(ax, x=True, y=True):
    from matplotlib.ticker import FuncFormatter, NullFormatter
    fmt = FuncFormatter(lambda v, _: f"{v:g}")
    from matplotlib.ticker import LogLocator
    for on, axis in ((x, ax.xaxis), (y, ax.yaxis)):
        if on:
            axis.set_major_locator(LogLocator(base=10, subs=(1.0, 2.0, 5.0)))
            axis.set_major_formatter(fmt)
            axis.set_minor_formatter(NullFormatter())


def plots(G, results, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#9c9c9c", "axes.labelcolor": "#333333",
                         "xtick.color": "#555555", "ytick.color": "#555555", "axes.spines.top": False,
                         "axes.spines.right": False})
    geoms = list(G)
    # 1. small multiples: every configuration (gray) + Pareto frontier per geometry, core-seconds
    fig, axes = plt.subplots(1, len(geoms), figsize=(4.2 * len(geoms), 3.6), sharey=True, squeeze=False)
    for i, (g, ax) in enumerate(zip(geoms, axes[0])):
        pts = list(G[g].values())
        ax.scatter([p["core_s"] for p in pts], [max(p["err_mha"], 1e-2) for p in pts], s=10, color="#c8c8c8",
                   label="all configurations (shots, b, K, t)", zorder=1)
        fr = pareto(pts, "core_s")
        ax.plot([p["core_s"] for p in fr], [max(p["err_mha"], 1e-2) for p in fr], color=COLORS[i % 3], lw=2,
                marker=MARKERS[i % 3], ms=6, mec="white", mew=1.5, label="Pareto frontier", zorder=3)
        ax.axhline(CHEMICAL_ACCURACY_MHA, color="#777777", lw=1, ls="--", zorder=0)
        ax.text(min(p["core_s"] for p in pts), CHEMICAL_ACCURACY_MHA * 1.08,
                "chemical accuracy 1.6 mHa", fontsize=7, color="#555555")
        ax.set_xscale("log"); ax.set_yscale("log"); _plain_log(ax)
        ax.set_title(g, fontsize=10)
        ax.set_xlabel("core-seconds [measured]")
        ax.grid(True, which="major", color="#eeeeee", lw=0.8)
        if i == 0:
            ax.set_ylabel("error vs exact, mHa [derived]")
            ax.legend(fontsize=7, frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(out / "fig1_error_vs_core_seconds.png", dpi=150)
    plt.close(fig)
    # 2. frontiers of all geometries on one axes, for each cost metric
    mets = ["core_s", "qpu_s", "time_to_result_s"]
    fig, axes = plt.subplots(1, len(mets), figsize=(4.2 * len(mets), 3.6), sharey=True, squeeze=False)
    for ax, m in zip(axes[0], mets):
        for i, g in enumerate(geoms):
            fr = pareto(list(G[g].values()), m)
            ax.plot([METRICS[m][0](p) for p in fr], [max(p["err_mha"], 1e-2) for p in fr], color=COLORS[i % 3],
                    lw=2, marker=MARKERS[i % 3], ms=6, mec="white", mew=1.5, label=g, drawstyle="steps-post")
        ax.axhline(CHEMICAL_ACCURACY_MHA, color="#777777", lw=1, ls="--")
        ax.set_xscale("log"); ax.set_yscale("log"); _plain_log(ax)
        ax.set_xlabel(METRICS[m][1].split(" [")[0] + (" [modeled]" if m == "qpu_s" else " [measured]"))
        ax.grid(True, which="major", color="#eeeeee", lw=0.8)
    axes[0][0].set_ylabel("best achievable error, mHa [derived]")
    axes[0][0].legend(fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(out / "fig2_frontiers_by_metric.png", dpi=150)
    plt.close(fig)
    # 3. headroom vs target (in-sample), per metric
    fig, ax = plt.subplots(figsize=(5.5, 3.6))
    for i, m in enumerate(["core_s", "qpu_s", "time_to_result_s"]):
        rs = [r for r in results if r["metric"] == m and r.get("shared")]
        if rs:
            ax.plot([r["target"] for r in rs], [100 * r["headroom"] for r in rs], color=COLORS[i], lw=2,
                    marker=MARKERS[i], ms=6, mec="white", mew=1.5, label=METRICS[m][1].split(" [")[0])
    ax.set_xscale("log"); _plain_log(ax, y=False)
    ax.set_xlabel("error target, mHa")
    ax.set_ylabel("headroom: 1 - oracle/shared-fixed cost, %")
    ax.grid(True, color="#eeeeee", lw=0.8)
    ax.legend(fontsize=8, frameon=False)
    ax.set_title("In-sample headroom: offline oracle (upper bound) vs shared fixed", fontsize=10)
    fig.tight_layout()
    fig.savefig(out / "fig3_headroom_vs_target.png", dpi=150)
    plt.close(fig)


def md_table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def report(points, runs, index, failed, manifest, out: Path, do_plots=True):
    out.mkdir(parents=True, exist_ok=True)
    G = by_geometry(points)
    geoms = list(G)
    n_plan = manifest["n_runs"]
    complete = len(runs) >= n_plan
    L = []
    L.append(f"# Headroom analysis: {manifest['name']} ({'COMPLETE' if complete else 'PRELIMINARY'})\n")
    L.append(f"Generated {time.strftime('%Y-%m-%d %H:%M')} by `python -m qcs.eval.headroom`. "
             f"Grid code commit `{manifest['git']['commit'][:7]}` on `{manifest['git']['branch']}`.\n")
    L.append(f"**Runs finished: {len(runs)}/{n_plan}.** Problem `{manifest['spec']['problem']}` (16 orbitals). "
             f"Single job per run, run sequentially, {manifest['spec']['runtime']['total_cores']} cores available, "
             f"1 thread per batch, job seed {manifest['spec']['seeds']} for every configuration.\n")
    L.append("Labels: **[measured]** classical wall clock, core-seconds, memory; **[modeled]** QPU time; "
             "**[derived]** errors vs exact (FCI) reference, frontiers, headroom. Nothing below is extrapolated; "
             "the *Limits* section lists what these numbers do not show.\n")
    cov = defaultdict(set)
    for r in runs:
        cov[r["geometry"]].add((r["shots"], r["b"], r["K"]))
    L.append(md_table(["geometry", "(shots, b, K) runs finished", "configurations incl. t"],
                      [[g, len(cov[g]), len(G[g])] for g in geoms]) + "\n")

    # 1. curves
    L.append("## 1. Error vs cost per geometry\n")
    L.append("Figure: `fig1_error_vs_core_seconds.png` (every configuration in gray, Pareto frontier in color) and "
             "`fig2_frontiers_by_metric.png` (frontiers for core-seconds, QPU-seconds, time to result). "
             "Full data: `curves.csv` (one row per configuration).\n")
    rows = []
    for g in geoms:
        best = min(G[g].values(), key=lambda p: p["err_mha"])
        rows.append([g, f"{best['err_mha']:.2f}", fmt_cfg(cfg_key(best)), f"{best['core_s']:.0f}",
                     f"{best['qpu_s']:.0f}", sum(p["err_mha"] <= CHEMICAL_ACCURACY_MHA for p in G[g].values())])
    L.append(md_table(["geometry", "lowest error mHa [derived]", "at", "core-s [measured]", "QPU-s [modeled]",
                       "# configs within 1.6 mHa"], rows) + "\n")
    for g in geoms:
        fr = pareto(list(G[g].values()), "core_s")
        L.append(f"**{g}: core-seconds Pareto frontier**\n")
        L.append(md_table(["core-s [measured]", "error mHa [derived]", "configuration", "QPU-s [modeled]",
                           "peak MB [measured]"],
                          [[f"{p['core_s']:.0f}", f"{p['err_mha']:.2f}", fmt_cfg(cfg_key(p)), f"{p['qpu_s']:.0f}",
                            f"{p['peak_mem_mb']:.0f}"] for p in fr]) + "\n")
    td = (TUTORIAL_DEFAULT["shots"], TUTORIAL_DEFAULT["b"], TUTORIAL_DEFAULT["K"], TUTORIAL_DEFAULT["t"])
    if all(td in G[g] for g in geoms):
        L.append("Tutorial default settings (" + fmt_cfg(td) + ") for reference: " + ", ".join(
            f"{g} {G[g][td]['err_mha']:.2f} mHa / {G[g][td]['core_s']:.0f} core-s" for g in geoms) + ".\n")

    # 2 + 3. headroom
    L.append("## 2-3. Three tiers: offline oracle, shared fixed, telemetry-only stopping\n")
    L.append(md_table(
        ["tier", "what it uses", "implementable?", "how it is chosen here"],
        [["**1. Offline per-geometry oracle**",
          "the exact reference energy of each geometry, and every recorded run",
          "**No.** It needs the answer the job is computing. It is an upper bound on savings, not a scheduler.",
          "cheapest configuration reaching the target, per geometry, in-sample"],
         ["**2. Best shared fixed configuration**", "nothing at run time; one setting for every job", "Yes",
          "the one (shots, b, K, t) reaching the target on all tuning geometries at the lowest total cost, "
          "in-sample; plus leave-one-out (LOO)"],
         ["**3. Shared setting + observable stopping**",
          "only the job's own best energy per iteration (no reference)", "Yes",
          f"one (shots, b, K, delta) for all jobs, in-sample; a job stops after {STOP_PATIENCE} consecutive "
          f"iterations each improving by < delta (delta in {STOP_DELTAS_MHA} mHa), else at the 10-iteration cap. "
          "Replayed on the recorded runs (each prefix is exactly what a live run would produce)."],
         ["P1 adaptive policy (Dev B)", "telemetry: string statistics, batch spread, gains, measured cost", "Yes",
          "**not measured in this report**"]]) + "\n")
    L.append("Tier 3 is a deliberately simple practical floor (it adapts only *when to stop*, not shots, b or K). "
             "It is not the P1 policy.\n")
    L.append("Headroom = 1 - (tier-1 total) / (tier-2 total): the most any policy could save over the best shared "
             "fixed setting on these runs. *LOO*: the shared configuration is chosen on the other geometries and "
             "applied to the held one, closer to how a fixed setting is used in practice.\n")
    achievable = max(min(p["err_mha"] for p in G[g].values()) for g in geoms)
    targets = [t for t in TARGETS_MHA if t >= achievable]
    L.append(f"Common achievable targets: every geometry reaches {achievable:.2f} mHa somewhere in the grid, so "
             f"targets {targets} mHa are evaluated.\n")
    results, hrows = [], []
    for m in METRICS:
        for t in targets:
            r = headroom(G, m, t)
            if r is None:
                continue
            results.append(r)
            if r["shared"] is None:
                hrows.append([METRICS[m][1], t, "-", "no single configuration reaches it on all", "-", "-", "-"])
                continue
            loo = r["loo"]
            loo_s = "; ".join(f"{g}: " + ("no candidate" if v is None else
                                          f"{'met' if v['met'] else 'MISSED'} ({v['err']:.1f} mHa, "
                                          f"{v['cost'] / v['oracle_cost']:.2f}x oracle)") for g, v in loo.items())
            hrows.append([METRICS[m][1], t, fmt_cfg(r["shared"]), f"{r['fixed_cost']:.0f}", f"{r['oracle_cost']:.0f}",
                          f"**{100 * r['headroom']:.0f}%**", loo_s])
    L.append(md_table(["cost metric", "target mHa", "tier 2: best shared fixed", "tier 2 total",
                       "tier 1 total (offline upper bound)", "headroom (in-sample)",
                       "LOO: tier-2 config chosen on the others, applied to held geometry"], hrows) + "\n")
    curves = run_curves(points)
    trows, tier3 = [], []
    for r in results:
        if not r.get("shared"):
            continue
        s3 = shared_with_stopping(curves, geoms, r["metric"], r["target"])
        gap = r["fixed_cost"] - r["oracle_cost"]
        if s3 is None:
            trows.append([METRICS[r["metric"]][1], r["target"], f"{r['fixed_cost']:.0f}", "no setting meets it", "-",
                          f"{r['oracle_cost']:.0f}", "-"])
            continue
        c3, (s, b, k, d), picks = s3
        rec = (r["fixed_cost"] - c3) / gap if gap > 0 else float("nan")
        tier3.append(dict(metric=r["metric"], target_mha=r["target"], tier2_cost=r["fixed_cost"], tier3_cost=c3,
                          tier1_cost=r["oracle_cost"], tier3_setting=f"{s // 1000}k shots, b={b}, K={k}, delta={d}",
                          **{f"tier3_stop_t_{g}": picks[g]["t"] for g in geoms},
                          **{f"tier3_err_{g}": picks[g]["err_mha"] for g in geoms}))
        trows.append([METRICS[r["metric"]][1], r["target"], f"{r['fixed_cost']:.0f}",
                      f"{c3:.0f} ({s // 1000}k, b={b}, K={k}, delta={d}; stops at t=" +
                      "/".join(str(picks[g]["t"]) for g in geoms) + ")",
                      f"{100 * (1 - c3 / r['fixed_cost']):.0f}%", f"{r['oracle_cost']:.0f}",
                      "-" if gap <= 0 else f"{100 * rec:.0f}%"])
    L.append("**Tier comparison.** Tier-3 saving is measured against tier 2 on the same recorded runs. "
             "'Share of headroom' = (tier 2 - tier 3) / (tier 2 - tier 1).\n")
    L.append(md_table(["cost metric", "target mHa", "tier 2 total", "tier 3 total (setting; stop iteration per "
                       "geometry)", "tier 3 saving vs tier 2", "tier 1 total (not implementable)",
                       "share of headroom recovered by tier 3"], trows) + "\n")
    orows = []
    for r in results:
        if r["metric"] == "core_s":
            orows.append([r["target"]] + [fmt_cfg(cfg_key(r["oracle"][g])) for g in geoms])
    L.append("Tier-1 offline oracle configurations (core-seconds; chosen with the reference energy, so not "
             "something a scheduler could pick):\n")
    L.append(md_table(["target mHa"] + geoms, orows) + "\n")

    # 4. trade-offs
    L.append("## 4. Sample, batch, CPU and memory trade-offs\n")
    tmax = max(p["t"] for p in points)
    L.append(f"Error after the last iteration (t = {tmax}) [derived] and core-seconds [measured], by shots x b, "
             "one table per K. `-` = run not finished or timed out before t.\n")
    shots_l = sorted({p["shots"] for p in points}); b_l = sorted({p["b"] for p in points})
    k_l = sorted({p["K"] for p in points})
    for g in geoms:
        for k in k_l:
            rows = []
            for s in shots_l:
                row = [f"{s // 1000}k"]
                for b in b_l:
                    p = G[g].get((s, b, k, tmax))
                    row.append("-" if p is None else f"{p['err_mha']:.2f} / {p['core_s']:.0f}")
                rows.append(row)
            L.append(f"**{g}, K={k}** (error mHa / core-s)\n")
            L.append(md_table(["shots \\ b"] + [str(b) for b in b_l], rows) + "\n")
    # batches vs cores: wall per iteration and core-s per iteration
    rows = []
    for b in b_l:
        for k in k_l:
            ps = [p for p in points if p["b"] == b and p["K"] == k]
            if ps:
                rows.append([b, k, f"{sum(p['iter_wall_s'] for p in ps) / len(ps):.1f}",
                             f"{sum(p['core_s'] / p['t'] for p in ps) / len(ps):.1f}",
                             f"{sum(p['max_dim'] for p in ps) / len(ps):,.0f}",
                             f"{max(p['peak_mem_mb'] for p in ps):.0f}"])
    L.append("Per-iteration cost by b and K, averaged over geometries, shots and iterations:\n")
    L.append(md_table(["b", "K", "wall per iteration s [measured]", "core-s per iteration [measured]",
                       "mean max subspace dim", "max peak memory MB [measured]"], rows) + "\n")
    mem = max(p["peak_mem_mb"] for p in points)
    L.append(f"Peak memory over the whole grid: **{mem:.0f} MB** per solve [measured], against a "
             f"{manifest['spec']['runtime']['mem_budget_mb']} MB budget.\n")

    # 5. failures
    L.append("## 5. Failed and timed-out configurations\n")
    to = [r for r in runs if r["stop_reason"] == "timeout"]
    L.append(f"Timed out (cap {manifest['spec']['max_wall_s_per_run']} s per run; finished iterations are kept "
             f"and used above): {len(to)}.\n")
    if to:
        L.append(md_table(["run", "iterations reached", "error at last iteration mHa"],
                          [[r["run_id"], r["iterations"], f"{r['final_err_mha']:.2f}"] for r in to]) + "\n")
    L.append(f"Failed: {len(failed)}.\n")
    if failed:
        L.append(md_table(["run", "error"], [[f["name"], f["error"]] for f in failed]) + "\n")
    not_run = n_plan - len(runs) - len({f['name'].split('.')[0] for f in failed})
    L.append(f"Not run yet: {max(0, not_run)}.\n")

    # 6. plateau
    L.append("## 6. Is there a plateau after iteration 5?\n")
    L.append("Per run: improvement from iteration 1 to the last one, how much of it comes after iteration 5, the "
             "iteration t90 by which 90% of it was reached, and the largest single-iteration improvement after "
             "iteration 5. Iteration-to-iteration differences are observable (the reference is a constant), so "
             "an online rule could see them. The window is 10 iterations; nothing beyond is known. "
             "Per-run data: `plateau.csv`.\n")
    pr = plateau_rows(curves)
    if pr:
        def summ(rows):
            fr = sorted(r["frac_gain_after_t5"] for r in rows)
            a5 = sorted(r["gain_after_t5"] for r in rows)
            return [len(rows), f"{median(fr):.0%}", f"{fr[0]:.0%} - {fr[-1]:.0%}", f"{median(a5):.2f}",
                    f"{a5[-1]:.2f}", f"{median(sorted(r['t90'] for r in rows)):.0f}",
                    sum(r["max_single_step_after_t5"] > 1.0 for r in rows)]
        hdr = ["runs", "median share of gain after t=5", "range", "median gain after t=5, mHa",
               "max gain after t=5, mHa", "median t90", "runs with a step > 1 mHa after t=5"]
        for label, key in (("geometry", "geometry"), ("shots", "shots"), ("samples per batch b", "b"),
                           ("batches K", "K")):
            groups = defaultdict(list)
            for r in pr:
                groups[r[key]].append(r)
            L.append(f"**By {label}**\n")
            L.append(md_table([label] + hdr, [[v] + summ(groups[v]) for v in sorted(groups)]) + "\n")
        n_tr = sum(r["truncated"] for r in pr)
        if n_tr:
            L.append(f"{n_tr} of these runs timed out before 10 iterations; their 'after t=5' window is shorter.\n")
    write_csv(out / "plateau.csv", pr)

    # 7. sensitivity
    L.append("## 7. Sensitivity to sampling, batches and iteration count\n")
    L.append("Main effect of a factor = spread (max - min) of the mean error across its levels, averaging over the "
             "other factors, at the last iteration all finished runs share. On a partial grid the levels may be "
             "unbalanced. Iteration effect = median improvement from t=1 to that iteration. [derived]\n")
    sr = sensitivity_rows(points, curves)
    L.append(md_table(["geometry", "runs", "at t", "shots effect mHa (best level)", "b effect mHa (best)",
                       "K effect mHa (best)", "iteration effect mHa (median)", "best / worst error mHa"],
                      [[r["geometry"], r["runs"], r["at_t"]] +
                       ["-" if r[f"{n}_effect_mha"] is None else f"{r[f'{n}_effect_mha']:.2f} ({r[f'{n}_best_level']})"
                        for n in ("shots", "b", "K")] +
                       [f"{r['iteration_gain_median_mha']:.2f}", f"{r['best_err_mha']:.2f} / {r['worst_err_mha']:.2f}"]
                       for r in sr]) + "\n")
    write_csv(out / "sensitivity.csv", sr)

    # 8. stopping diagnostics
    L.append("## 8. Why the observable stopping rule does poorly, and candidate signals\n")
    L.append("Remaining gain = (best energy where the rule stops) - (best energy at the last recorded iteration), "
             "a difference of the job's own energies, so it needs no reference. 'Premature' = more than 1 mHa "
             "still to come within the recorded window. [derived, replayed]\n")
    dr = stop_rule_diagnostics(curves)
    L.append(md_table(["delta mHa", "runs", "rule fired", "median stop t", "median remaining mHa",
                       "max remaining mHa", "premature (> 1 mHa left)"],
                      [[r["delta_mha"], r["runs"], r["fired"], f"{r['median_stop_t']:.0f}",
                        f"{r['median_remaining_mha']:.2f}", f"{r['max_remaining_mha']:.2f}", r["premature_gt1mha"]]
                       for r in dr]) + "\n")
    sg = signal_rows(curves)
    sc = signal_scores(sg)
    L.append("Candidate observable signals at iteration t, scored against the remaining gain. Spearman rho > 0 "
             "and AUC > 0.5 mean the signal is larger when more improvement is still to come (AUC for 'more than "
             "1 mHa still to come'). Points from the same run are not independent, so treat these as descriptive, "
             "not as significance tests. The pooled rho is inflated because remaining gain falls with t by construction; the within-t rho removes that. `batch_spread` exists only for K > 1.\n")
    L.append(md_table(["signal", "points", "runs", "Spearman rho (pooled)", "rho within same t (median over t)",
                       "AUC (> 1 mHa left)", "points with > 1 mHa left"],
                      [[r["signal"], r["n_points"], r["n_runs"], f"{r['spearman_vs_remaining']:.2f}",
                        "-" if r["spearman_within_t_median"] is None else
                        f"{r['spearman_within_t_median']:.2f} ({r['n_t_groups']} t)",
                        f"{r['auc_remaining_gt_1mha']:.2f}", r["n_remaining_gt_1mha"]] for r in sc]) + "\n")
    write_csv(out / "stop_diagnostics.csv", dr)
    write_csv(out / "stop_signals.csv", sg)
    write_csv(out / "stop_signal_scores.csv", sc)

    # limits
    L.append("## Limits: what these numbers do not show\n")
    L.append("- **One seed per configuration.** The oracle picks the cheapest configuration that reached the target "
             "with this seed; part of its advantage can be luck (winner's curse), which inflates headroom. Seed "
             "variation has not been measured.\n"
             "- **In-sample.** Oracle and shared fixed are both chosen on these 3 tuning geometries. Held-out "
             "geometries were not run. The LOO column is the only out-of-sample check, and it uses 2 geometries "
             "to pick a setting.\n"
             "- **Tier 1 is not a scheduler.** It picks settings with the exact answer in hand, so it bounds what any "
             "policy could save; an online policy must find settings from telemetry and pays for exploring. Reaching a fraction of this "
             "headroom is the realistic aim.\n"
             "- **Grid only.** Settings between grid points, shots added between iterations, threads > 1 per "
             "batch and max_dim caps were not run.\n"
             "- **Single job.** No contention between jobs; multi-tenant effects are not measured here.\n"
             "- QPU time is modeled (2 s overhead + 0.2 ms/shot), not hardware time. The weight 100 in the "
             "combined metric is an assumption.\n")
    (out / "report.md").write_text("\n".join(L))
    write_csv(out / "curves.csv", [{**p, "config": fmt_cfg(cfg_key(p))} for p in points])
    hr = []
    for r in results:
        if r.get("shared"):
            hr.append(dict(metric=r["metric"], target_mha=r["target"], shared_config=fmt_cfg(r["shared"]),
                           fixed_cost=r["fixed_cost"], oracle_cost=r["oracle_cost"], headroom=r["headroom"],
                           n_shared_feasible=r["n_shared_feasible"],
                           **{f"oracle_{g}": fmt_cfg(cfg_key(r["oracle"][g])) for g in geoms}))
    write_csv(out / "headroom.csv", hr)
    write_csv(out / "tiers.csv", tier3)
    if do_plots:
        plots(G, results, out)
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("grid_dir")
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-plots", action="store_true")
    a = ap.parse_args()
    points, runs, index, failed, manifest = load_grid(Path(a.grid_dir))
    if not points:
        raise SystemExit("no finished runs yet")
    report(points, runs, index, failed, manifest, Path(a.out), do_plots=not a.no_plots)
    print(f"wrote {a.out}/report.md ({len(runs)}/{manifest['n_runs']} runs)")


if __name__ == "__main__":
    main()
