"""Shared-budget allocation across heterogeneous SQD jobs (offline, from single-job grid runs).

STATUS: written by Dev A (Jai, with Claude Code) for the grid_v1 analysis, 2026-12-12/13. NOT yet reviewed by
Dev B, who owns qcs/eval (docs/ARCHITECTURE.md). Results from this module are analysis outputs, not reviewed code.

  python -m qcs.eval.budget data/n2_631g_fc/telemetry/grid_v1 --out results/analysis_prelim

Question: with one total core-second budget B for a set of jobs (here: the 3 tuning geometries, one job each),
how much better is the final error when the budget is split unevenly, by job, than with one shared setting?
And how much of that can a rule using only observable telemetry recover?

Policies, from least to most informed:
  shared fixed      one (shots, b, K, t) for every job; Sum cost <= B. [implementable; setting chosen in-sample]
  round-robin       one (shots, b, K) for every job; iterations handed out one job at a time in turn until the
                    next one does not fit. [implementable; base chosen in-sample; replayed]
  greedy-gain       same base; every job runs 2 iterations, then each further iteration goes to the job with the
                    largest (last observed energy gain) / (last iteration's core-seconds) that still fits.
                    Uses only the jobs' own energies and measured costs. [telemetry-only; replayed]
  oracle            any recorded configuration per job, chosen with the reference energies to optimise the
                    objective under the budget. [offline; reference-informed; NOT implementable; upper bound]

Objectives reported (all [derived], evaluation only):
  sum_err           sum of errors in mHa (dominated by the hardest job)
  mean_norm_err     mean of err_g / s_g, where s_g = median iteration-1 error of job g (scale-free; each job counts
                    equally)
  max_norm_err      worst job's normalised error (fairness)
  n_within          jobs within (their best error in the grid + 2 mHa)
Every policy is optimised for (or selected on) mean_norm_err. Costs: core-seconds [measured]. Shots/QPU time are
fixed by the base setting and are not re-allocated here. Costs are additive: contention between concurrent jobs
is not modeled. Replay is exact for the recorded prefix of each run (same seed, same RNG order).
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
from pathlib import Path
from statistics import median

from qcs.eval.headroom import (COLORS, MARKERS, _plain_log, by_geometry, load_grid, md_table, pareto, run_curves)

COLORS4 = COLORS + ["#f2a600"]  # validated 4-slot palette; identity also by marker + legend + table
MARKERS4 = MARKERS + ["D"]
WITHIN_MHA = 2.0


def scales(G):
    return {g: median(p["err_mha"] for p in pts.values() if p["t"] == 1) for g, pts in G.items()}


def score(errs, sc, best):
    norm = {g: errs[g] / sc[g] for g in errs}
    return dict(sum_err=sum(errs.values()), mean_norm_err=sum(norm.values()) / len(norm),
                max_norm_err=max(norm.values()), n_within=sum(errs[g] <= best[g] + WITHIN_MHA for g in errs))


def oracle(G, B, sc, best):
    fronts = {g: pareto(list(G[g].values()), "core_s") for g in G}
    geoms = list(G)
    top = None
    for combo in itertools.product(*(fronts[g] for g in geoms)):
        cost = sum(p["core_s"] for p in combo)
        if cost > B:
            continue
        s = score({g: p["err_mha"] for g, p in zip(geoms, combo)}, sc, best)
        if top is None or s["mean_norm_err"] < top[0]["mean_norm_err"]:
            top = (s, cost, {g: p for g, p in zip(geoms, combo)})
    return top


def shared_fixed(G, B, sc, best):
    geoms = list(G)
    common = set.intersection(*(set(G[g]) for g in geoms))
    top = None
    for c in common:
        cost = sum(G[g][c]["core_s"] for g in geoms)
        if cost > B:
            continue
        s = score({g: G[g][c]["err_mha"] for g in geoms}, sc, best)
        if top is None or s["mean_norm_err"] < top[0]["mean_norm_err"]:
            top = (s, cost, c)
    return top


def _iter_costs(c):
    return [c[0]["core_s"]] + [c[i]["core_s"] - c[i - 1]["core_s"] for i in range(1, len(c))]


def replay(curves, geoms, base, B, sc, best, rule):
    cs = {g: curves.get((g, *base)) for g in geoms}
    if any(c is None or len(c) < 2 for c in cs.values()):
        return None
    costs = {g: _iter_costs(c) for g, c in cs.items()}
    n = {g: 0 for g in geoms}
    spent = 0.0
    warm = 2 if rule == "greedy" else 1
    for _ in range(warm):  # every job gets its first iteration(s)
        for g in geoms:
            if spent + costs[g][n[g]] > B:
                return None
            spent += costs[g][n[g]]
            n[g] += 1
    turn = 0
    while True:
        cand = [g for g in geoms if n[g] < len(cs[g]) and spent + costs[g][n[g]] <= B]
        if not cand:
            break
        if rule == "greedy":
            def util(g):
                c, k = cs[g], n[g]
                gain = (c[k - 2]["energy"] - c[k - 1]["energy"]) * 1e3  # observable, last completed iteration
                return gain / costs[g][k - 1]
            g = max(cand, key=util)
        else:  # round-robin in fixed order
            order = geoms[turn % len(geoms):] + geoms[:turn % len(geoms)]
            g = next(x for x in order if x in cand)
            turn = geoms.index(g) + 1
        spent += costs[g][n[g]]
        n[g] += 1
    errs = {g: cs[g][n[g] - 1]["err_mha"] for g in geoms}
    return score(errs, sc, best), spent, dict(n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("grid_dir")
    ap.add_argument("--out", required=True)
    ap.add_argument("--budgets", type=int, default=12)
    a = ap.parse_args()
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    points, runs, _, _, manifest = load_grid(Path(a.grid_dir))
    G, curves = by_geometry(points), run_curves(points)
    geoms = list(G)
    sc = scales(G)
    best = {g: min(p["err_mha"] for p in G[g].values()) for g in geoms}
    lo = sum(min(p["core_s"] for p in G[g].values()) for g in geoms)
    hi = sum(max(p["core_s"] for p in G[g].values()) for g in geoms)
    budgets = [lo * (hi / lo) ** (i / (a.budgets - 1)) for i in range(a.budgets)]
    bases = sorted({k[1:] for k in curves if all((g, *k[1:]) in curves for g in geoms)})

    rows, paired, series = [], [], {k: [] for k in ("shared fixed", "round-robin", "greedy-gain", "oracle")}
    for B in budgets:
        o = oracle(G, B, sc, best)
        sf = shared_fixed(G, B, sc, best)
        rr = {b: replay(curves, geoms, b, B, sc, best, "rr") for b in bases}
        gr = {b: replay(curves, geoms, b, B, sc, best, "greedy") for b in bases}
        for b in bases:
            if rr[b] and gr[b]:
                paired.append(dict(budget=B, base=b, rr=rr[b][0]["mean_norm_err"], greedy=gr[b][0]["mean_norm_err"]))
        rr_best = min((v for v in rr.values() if v), key=lambda v: v[0]["mean_norm_err"], default=None)
        gr_best = min((v for v in gr.values() if v), key=lambda v: v[0]["mean_norm_err"], default=None)
        for name, v in (("shared fixed", sf), ("round-robin", rr_best), ("greedy-gain", gr_best), ("oracle", o)):
            series[name].append((B, None if v is None else v[0]["mean_norm_err"]))
        def cell(v):
            if v is None:
                return "-"
            s = v[0]
            return f"{s['mean_norm_err']:.3f} / {s['max_norm_err']:.2f} / {s['sum_err']:.1f} / {s['n_within']}"
        rec = "-"
        if sf and o and gr_best and sf[0]["mean_norm_err"] > o[0]["mean_norm_err"]:
            rec = f"{100 * (sf[0]['mean_norm_err'] - gr_best[0]['mean_norm_err']) / (sf[0]['mean_norm_err'] - o[0]['mean_norm_err']):.0f}%"
        gap = "-" if not (sf and o) else f"{100 * (1 - o[0]['mean_norm_err'] / sf[0]['mean_norm_err']):.0f}%"
        rows.append([f"{B:.0f}", cell(sf), cell(rr_best), cell(gr_best), cell(o), gap, rec])

    wins = sum(p["greedy"] < p["rr"] - 1e-9 for p in paired)
    ties = sum(abs(p["greedy"] - p["rr"]) <= 1e-9 for p in paired)
    diffs = sorted(p["greedy"] - p["rr"] for p in paired)
    L = [f"# Shared-budget allocation ({len(runs)}/{manifest['n_runs']} runs; "
         f"{'COMPLETE' if len(runs) >= manifest['n_runs'] else 'PRELIMINARY'})\n",
         "Jobs: " + ", ".join(geoms) + ", one job each, sharing one core-second budget [measured costs, additive, "
         "no contention modeled]. Normalisation scale s_g (median iteration-1 error, mHa): " +
         ", ".join(f"{g} {sc[g]:.1f}" for g in geoms) + ".\n",
         "Policies: **shared fixed** (implementable, in-sample setting), **round-robin** and **greedy-gain** "
         "(implementable; replayed; greedy uses only observed energies and measured costs), **oracle** "
         "(offline, uses reference energies, **not implementable**, upper bound). Bases for round-robin and "
         "greedy are chosen in-sample per budget.\n",
         "Cells: mean normalised error / worst normalised error / sum of errors mHa / jobs within best+2 mHa. "
         "Lower is better except the last.\n",
         md_table(["budget core-s", "shared fixed", "round-robin", "greedy-gain (telemetry only)",
                   "oracle (offline, not implementable)", "oracle gain vs shared fixed",
                   "share of that gain recovered by greedy"], rows) + "\n",
         f"**Paired check, same base setting and budget:** greedy-gain better than round-robin in {wins} of "
         f"{len(paired)} cases, equal in {ties}; median difference in mean normalised error "
         f"{median(diffs) if diffs else float('nan'):+.3f} (negative = greedy better). Cases from the same runs "
         "are not independent.\n",
         "## Caveats\n- 3 jobs, all geometries of one molecule; one seed per configuration.\n- The oracle can mix "
         "shots/b/K per job; greedy and round-robin only re-allocate iterations within one shared base, so part "
         "of the oracle gap is out of their reach by construction.\n- Bases and the shared setting are chosen "
         "in-sample with the reference (generous to every implementable policy alike).\n- No contention: "
         "concurrent jobs would slow each other; makespan and slowdown are not measured here.\n"]
    (out_dir / "budget.md").write_text("\n".join(L))
    (out_dir / "budget.json").write_text(json.dumps(dict(budgets=budgets, series=series, paired=[
        dict(p, base=list(p["base"])) for p in paired]), indent=1))
    plot(series, out_dir)
    print(f"wrote {out_dir}/budget.md ({len(runs)} runs)")


def plot(series, out_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    for i, (name, pts) in enumerate(series.items()):
        pts = [(b, v) for b, v in pts if v is not None]
        if pts:
            ax.plot([b for b, _ in pts], [v for _, v in pts], color=COLORS4[i], lw=2, marker=MARKERS4[i], ms=6,
                    mec="white", mew=1.5, ls="--" if name == "oracle" else "-",
                    label=name + (" (offline, not implementable)" if name == "oracle" else ""))
    ax.set_xscale("log"); _plain_log(ax, y=False)
    ax.set_xlabel("shared budget, core-seconds [measured]")
    ax.set_ylabel("mean normalised error [derived]")
    ax.grid(True, color="#eeeeee", lw=0.8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(fontsize=8, frameon=False)
    ax.set_title("Shared-budget allocation across 3 jobs", fontsize=10)
    fig.tight_layout()
    fig.savefig(out_dir / "budget_allocation.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
