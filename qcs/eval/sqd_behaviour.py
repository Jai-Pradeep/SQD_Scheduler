"""SQD behaviour on the recorded grid: subspace quantity vs quality, configuration recovery, cost, sensitivity.

STATUS: written by Dev A (Jai, with Claude Code) for the grid_v1 analysis, 2026-12-12/13. NOT yet reviewed by
Dev B, who owns qcs/eval (docs/ARCHITECTURE.md). Results from this module are analysis outputs, not reviewed code.

  python -m qcs.eval.sqd_behaviour data/n2_631g_fc/telemetry/grid_v1 --out results/sqd_analysis

Data: finished grid runs (telemetry.jsonl, config.json) and the committed shot pools. No SQD solve is run.
Offline steps use only recover_configurations + subsample + batch_to_ci_strings (milliseconds to seconds each):
  * iteration 0 of every run is rebuilt EXACTLY (same pool prefix, seed, Hartree-Fock occupancies, RNG order as the
    runtime) and checked against the recorded subspace dimensions; later iterations depend on solver occupancies
    and carry-over that the telemetry does not record, so they cannot be rebuilt without solves;
  * a recovery experiment compares recovery driven by Hartree-Fock occupancies with recovery driven by occupancies
    estimated from the valid shots (a stand-in for the solver's occupancies, which are not recorded).
Reads reference energies (errors), so it lives in qcs/eval.

Labels: [measured] times, memory, energies from live runs; [modeled] QPU time; [derived] errors and statistics;
[offline] quantities recomputed from pools without solving.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

import numpy as np

from qcs.eval.headroom import COLORS, MARKERS, _plain_log, md_table
from qcs.eval.metrics import reference_energy

PROBLEM = "n2_631g_fc"


# ------------------------------------------------------------------------------------------------- loading
def load_runs(grid: Path):
    runs = []
    for d in sorted((grid / "runs").iterdir()):
        if d.name.startswith(".") or not (d / "summary.json").exists():
            continue
        cfg = json.loads((d / "config.json").read_text())
        r = cfg["run"]
        its = [json.loads(l) for l in (d / "telemetry.jsonl").read_text().splitlines()]
        its = [x for x in its if x["type"] == "iteration"]
        e_ref = reference_energy(cfg["problem"], r["geometry"])
        for x in its:
            x["it_energy"] = min(x["batch_energies"])
            x["it_err"] = (x["it_energy"] - e_ref) * 1e3
            x["best_err"] = (x["best_energy"] - e_ref) * 1e3
            x["batch_err"] = [(e - e_ref) * 1e3 for e in x["batch_energies"]]
        runs.append(dict(id=r["run_id"], g=r["geometry"], shots=r["shots"], b=r["samples_per_batch"],
                         K=r["num_batches"], seed=r["seed"], its=its, e_ref=e_ref))
    return runs


def spearman(x, y):
    from scipy.stats import spearmanr
    return float(spearmanr(x, y).statistic) if len(x) > 2 else float("nan")


# ------------------------------------------------------------------------------------------------- Inv. 2a
def recovery_jump(runs):
    """Iteration 0 -> 1 change: energy of the iteration's best batch, strings, and the share of the total gain."""
    rows = []
    for r in runs:
        its = r["its"]
        if len(its) < 3:
            continue
        j = its[0]["it_err"] - its[1]["it_err"]
        tot = its[0]["best_err"] - its[-1]["best_err"]
        rows.append(dict(run=r["id"], g=r["g"], shots=r["shots"], b=r["b"], K=r["K"], jump_mha=j,
                         total_gain_mha=tot, jump_share=j / tot if tot > 0 else float("nan"),
                         strings_it0=float(np.mean(its[0]["batch_strings"])),
                         strings_it1=float(np.mean(its[1]["batch_strings"])),
                         later_gain_per_iter=(its[1]["best_err"] - its[-1]["best_err"]) / (len(its) - 2)))
    return rows


def it0_residuals(runs):
    """Per geometry: fit log err vs log dim on iterations >= 2 (index >= 1 after the first occupancy update... we
    use iteration index >= 2 to stay clear of the transition), then the residual factor of iteration 0 and 1."""
    out, pts = [], defaultdict(list)
    for r in runs:
        for x in r["its"]:
            for d, e in zip(x["batch_dims"], x["batch_err"]):
                pts[r["g"]].append((x["iteration"], d, e))
    for g, p in sorted(pts.items()):
        late = np.array([(d, e) for i, d, e in p if i >= 2 and e > 0])
        X = np.column_stack([np.ones(len(late)), np.log10(late[:, 0])])
        coef, *_ = np.linalg.lstsq(X, np.log10(late[:, 1]), rcond=None)
        row = dict(g=g, slope_late=coef[1])
        for it in (0, 1, 2):
            q = np.array([(d, e) for i, d, e in p if i == it and e > 0])
            res = np.log10(q[:, 1]) - (coef[0] + coef[1] * np.log10(q[:, 0]))
            row[f"factor_it{it}"] = 10 ** float(np.median(res))
        out.append(row)
    return out, pts


# ------------------------------------------------------------------------------------------------- Inv. 1 offline
def _ints_from_bitmatrix(bm: np.ndarray, norb: int):
    """Rows laid out [b_{N-1}..b_0, a_{N-1}..a_0] -> (alpha ints, beta ints) with bit i = orbital i."""
    w = (1 << np.arange(norb - 1, -1, -1)).astype(np.int64)
    beta = bm[:, :norb].astype(np.int64) @ w
    alpha = bm[:, norb:].astype(np.int64) @ w
    return alpha, beta


def rebuild_it0(runs):
    """Exact iteration-0 subspaces of every run, with quality measures per batch."""
    from qcs.sampling import load_pool
    from qcs.sqd_step import SQDJob
    pools, rows, mism = {}, [], 0
    for r in runs:
        if r["g"] not in pools:
            pools[r["g"]] = load_pool(PROBLEM, r["g"])
        pool = pools[r["g"]]
        job = SQDJob(r["g"], pool, seed=r["seed"], symmetrize_spin=True)
        job.add_shots(r["shots"])
        prep = job.prepare(r["b"], r["K"], None)
        rec0 = r["its"][0]
        dims = [len(sa) * len(sb) for sa, sb in prep.subspaces]
        if dims != rec0["batch_dims"]:
            mism += 1
            continue
        na = pool.nelec[0]
        hf = (1 << na) - 1
        a, b = pool.alpha[: r["shots"]], pool.beta[: r["shots"]]
        ok = (np.bitwise_count(a) == na) & (np.bitwise_count(b) == pool.nelec[1])
        va, vb = a[ok], b[ok]
        seen = np.union1d(np.unique(va), np.unique(vb))
        for k, ((sa, _), err) in enumerate(zip(prep.subspaces, rec0["batch_err"])):
            s = np.asarray(sa, np.int64)
            cov = float(np.mean(np.isin(va, s) & np.isin(vb, s)))
            exc = np.bitwise_count(s & ~hf)
            rows.append(dict(run=r["id"], g=r["g"], shots=r["shots"], b=r["b"], K=r["K"], batch=k,
                             strings=len(s), dim=len(s) ** 2, err_mha=err, coverage=cov,
                             recovered_only=float(np.mean(~np.isin(s, seen))),
                             mean_exc=float(exc.mean()), frac_exc_ge3=float(np.mean(exc >= 3)),
                             winner=k == int(np.argmin(rec0["batch_err"])), set=s))
    return rows, mism


def quality_beyond_size(rows):
    """Per geometry: does coverage / excitation explain iteration-0 batch error beyond dimension?"""
    out = []
    for g in sorted({r["g"] for r in rows}):
        q = [r for r in rows if r["g"] == g]
        ld = np.log10([r["dim"] for r in q])
        le = np.log10([r["err_mha"] for r in q])
        X = np.column_stack([np.ones(len(q)), ld])
        coef, *_ = np.linalg.lstsq(X, le, rcond=None)
        res = le - X @ coef
        r2 = 1 - np.sum(res ** 2) / np.sum((le - le.mean()) ** 2)
        out.append(dict(g=g, n=len(q), slope=coef[1], r2_size=r2, resid_factor=10 ** np.std(res),
                        rho_res_coverage=spearman(res, [r["coverage"] for r in q]),
                        rho_res_mean_exc=spearman(res, [r["mean_exc"] for r in q]),
                        rho_res_recovered_only=spearman(res, [r["recovered_only"] for r in q]),
                        rho_size_coverage=spearman(ld, [r["coverage"] for r in q])))
    # within-run: among K >= 2 batches of one iteration, does the larger subspace win?
    by_run = defaultdict(list)
    for r in rows:
        by_run[r["run"]].append(r)
    pairs = larger_better = cov_better = 0
    for bs in by_run.values():
        for i in range(len(bs)):
            for j in range(i + 1, len(bs)):
                a, b = bs[i], bs[j]
                if a["dim"] == b["dim"] or a["err_mha"] == b["err_mha"]:
                    continue
                pairs += 1
                larger_better += (a["dim"] > b["dim"]) == (a["err_mha"] < b["err_mha"])
                cov_better += (a["coverage"] > b["coverage"]) == (a["err_mha"] < b["err_mha"])
    return out, dict(pairs=pairs, larger_wins=larger_better, higher_coverage_wins=cov_better)


def jaccard(a, b):
    return len(np.intersect1d(a, b)) / len(np.union1d(a, b))


def overlaps(rows):
    """Jaccard similarity of iteration-0 string sets: between batches of a run; across shots; across b."""
    by = {(r["g"], r["shots"], r["b"], r["K"], r["batch"]): r["set"] for r in rows}
    out = defaultdict(list)
    for (g, s, b, k, i), st in by.items():
        if i > 0:
            out[("between batches", g)].append(jaccard(st, by[(g, s, b, k, 0)]))
        if k == 1 and i == 0:
            for s2 in (50000, 100000):
                if s2 > s and (g, s2, b, 1, 0) in by:
                    out[("20k/50k vs more shots", g)].append(jaccard(st, by[(g, s2, b, 1, 0)]))
            for b2 in (1000, 2000):
                if b2 > b and (g, s, b2, 1, 0) in by:
                    out[("b vs larger b", g)].append(jaccard(st, by[(g, s, b2, 1, 0)]))
    return {k: (len(v), float(np.median(v)), float(min(v)), float(max(v))) for k, v in sorted(out.items())}


def key_strings(rows, g, norb=16, na=5, gap_mha=8.0):
    """Split iteration-0 batches of geometry g into a low- and a high-error group at the largest error gap
    (only if the gap is >= gap_mha), restricted to batches of similar size, and list strings present in every
    low-error batch and absent from every high-error batch. Orbitals are numbered from the active space (0 =
    lowest); HF occupies 0..na-1."""
    smin = min(r["strings"] for r in rows if r["g"] == g)
    q = sorted((r for r in rows if r["g"] == g and r["strings"] <= 1.15 * smin), key=lambda r: r["err_mha"])
    if len(q) < 4:
        return None
    errs = [r["err_mha"] for r in q]
    gaps = [(errs[i + 1] - errs[i], i) for i in range(len(errs) - 1)]
    gap, i = max(gaps)
    if gap < gap_mha:
        return dict(g=g, gap_mha=gap, split=False)
    good, bad = q[: i + 1], q[i + 1:]
    common_good = good[0]["set"]
    for r in good[1:]:
        common_good = np.intersect1d(common_good, r["set"])
    in_bad = np.unique(np.concatenate([r["set"] for r in bad]))
    key = np.setdiff1d(common_good, in_bad)
    hf = (1 << na) - 1

    def describe(s):
        holes = [o for o in range(na) if not (s >> o) & 1]
        parts = [o for o in range(na, norb) if (s >> o) & 1]
        return f"{'+'.join(map(str, holes))} -> {'+'.join(map(str, parts))}"
    return dict(g=g, split=True, gap_mha=gap, n_good=len(good), n_bad=len(bad),
                good_err=(min(errs[: i + 1]), max(errs[: i + 1])), bad_err=(min(errs[i + 1:]), max(errs[i + 1:])),
                good_strings=(min(r["strings"] for r in good), max(r["strings"] for r in good)),
                bad_strings=(min(r["strings"] for r in bad), max(r["strings"] for r in bad)),
                key=[dict(string=int(s), excitation=int(np.bitwise_count(s & ~hf)), orbitals=describe(int(s)))
                     for s in key])


# ------------------------------------------------------------------------------------------------- Inv. 2b offline
def recovery_experiment(geoms, shots=50000, seeds=(0, 1, 2, 3, 4)):
    """HF-occupancy recovery vs recovery with occupancies estimated from the valid shots (proxy for the solver's)."""
    from qiskit_addon_sqd.configuration_recovery import recover_configurations
    from qcs.sampling import load_pool
    from qcs.sqd_step import SQDJob
    out = []
    for g in geoms:
        pool = load_pool(PROBLEM, g)
        na, nb = pool.nelec
        job = SQDJob(g, pool, seed=0)
        job.add_shots(shots)
        raw, probs = job.raw()
        a, b = pool.alpha[:shots], pool.beta[:shots]
        ok = (np.bitwise_count(a) == na) & (np.bitwise_count(b) == nb)
        bits = np.arange(pool.norb)
        occ_a = ((a[ok][:, None] >> bits) & 1).mean(0)
        occ_b = ((b[ok][:, None] >> bits) & 1).mean(0)
        frac = float(np.sum(np.minimum(occ_a, 1 - occ_a)) + np.sum(np.minimum(occ_b, 1 - occ_b)))
        seen = np.union1d(np.unique(a[ok]), np.unique(b[ok]))
        hf = (1 << na) - 1
        row = dict(g=g, shots=shots, valid_fraction=float(ok.mean()), fractional_electrons=frac,
                   occ_homo=float(occ_a[na - 1]), occ_lumo=float(occ_a[na]))
        for name, occ in (("hf", job.occupancies), ("sampled", (occ_a, occ_b))):
            union, per_seed, mass, exc = np.array([], np.int64), [], [], []
            for sd in seeds:
                bm, p = recover_configurations(raw, probs, occ, na, nb, rand_seed=sd)
                al, be = _ints_from_bitmatrix(np.asarray(bm), pool.norb)
                strs = np.union1d(al, be)
                new = np.setdiff1d(strs, seen)
                per_seed.append(len(new))
                union = np.union1d(union, new)
                is_new = ~np.isin(al, seen) | ~np.isin(be, seen)
                mass.append(float(p[is_new].sum()))
                exc.append(float(np.bitwise_count(new & ~hf).mean()) if len(new) else 0.0)
            row[f"{name}_new_strings_per_run"] = float(np.mean(per_seed))
            row[f"{name}_new_strings_union_{len(seeds)}runs"] = len(union)
            row[f"{name}_mass_on_new"] = float(np.mean(mass))
            row[f"{name}_new_mean_exc"] = float(np.mean(exc))
        out.append(row)
    return out


# ------------------------------------------------------------------------------------------------- Inv. 3
def cost_rows(runs):
    rows = []
    for r in runs:
        prev = None
        for x in r["its"]:
            s = x["batch_solve_s"]
            gain = None if prev is None else prev - x["best_err"]
            rows.append(dict(g=r["g"], shots=r["shots"], b=r["b"], K=r["K"], t=x["iteration"] + 1,
                             dim=max(x["batch_dims"]), core_s=x["core_seconds"], wall=x["classical_wall_s"],
                             prep_s=x["prep_s"], solve_max=max(s), solve_sum=sum(s),
                             imbalance=max(s) / (sum(s) / len(s)),
                             loser_share=(sum(s) - s[int(np.argmin(x["batch_energies"]))]) / sum(s),
                             gain=gain, gain_per_core_s=None if gain is None else gain / x["core_seconds"]))
            prev = x["best_err"]
    return rows


def cost_to_reach(runs, thresholds):
    """Per geometry and threshold: cumulative measured core-seconds at which each run first reaches it."""
    out = []
    for g in sorted({r["g"] for r in runs}):
        for T in thresholds[g]:
            costs = []
            for r in runs:
                if r["g"] != g:
                    continue
                c = 0.0
                for x in r["its"]:
                    c += x["core_seconds"]
                    if x["best_err"] <= T:
                        costs.append((c, r["id"]))
                        break
            if len(costs) >= 3:
                cs = sorted(costs)
                out.append(dict(g=g, target=T, runs_reaching=len(cs), runs_total=sum(r["g"] == g for r in runs),
                                min=cs[0][0], median=median(c for c, _ in cs), max=cs[-1][0], cheapest=cs[0][1]))
    return out


# ------------------------------------------------------------------------------------------------- Inv. 4
def sensitivity(runs, t=10):
    """Main effects at iteration t on BALANCED subsets: shots and K within each b; b only where all b exist."""
    fin = {(r["g"], r["shots"], r["b"], r["K"]): r["its"][t - 1]["best_err"] for r in runs if len(r["its"]) >= t}
    out = []
    geoms = sorted({k[0] for k in fin})
    bs = sorted({k[2] for k in fin})
    for g in geoms:
        for b in bs:
            cell = {k: v for k, v in fin.items() if k[0] == g and k[2] == b}
            if len(cell) < 9:
                continue
            for fac, idx in (("shots", 1), ("K", 3)):
                lv = defaultdict(list)
                for k, v in cell.items():
                    lv[k[idx]].append(v)
                m = {k: float(np.mean(v)) for k, v in lv.items()}
                out.append(dict(g=g, subset=f"b={b} (complete)", factor=fac, means=m,
                                effect=max(m.values()) - min(m.values())))
        common = [k[1:] for k in fin if k[0] == g and all((g, k[1], bb, k[3]) in fin for bb in bs)]
        common = sorted(set((s, k) for s, _, k in common))
        if common and len(bs) > 1:
            m = {bb: float(np.mean([fin[(g, s, bb, k)] for s, k in common])) for bb in bs}
            out.append(dict(g=g, subset=f"{len(common)} (shots, K) cells present at every b", factor="b", means=m,
                            effect=max(m.values()) - min(m.values())))
        it_gain = [r["its"][0]["best_err"] - r["its"][t - 1]["best_err"] for r in runs
                   if r["g"] == g and len(r["its"]) >= t]
        out.append(dict(g=g, subset="all finished runs", factor="iterations 1->10", means={},
                        effect=float(median(it_gain))))
    return out


# ------------------------------------------------------------------------------------------------- figures
def figures(runs, pts, it0_rows, cost, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    geoms = sorted(pts)
    # F1: error vs dim, iteration 0 / 1 highlighted
    fig, axes = plt.subplots(1, len(geoms), figsize=(4.2 * len(geoms), 3.6), squeeze=False)
    for i, (g, ax) in enumerate(zip(geoms, axes[0])):
        p = pts[g]
        for it, col, lab, mk in ((None, "#c8c8c8", "iterations 3-10", "o"), (1, COLORS[1], "iteration 2", "s"),
                                 (0, COLORS[0], "iteration 1 (HF-occupancy recovery)", "o")):
            q = [(d, e) for j, d, e in p if (j >= 2 if it is None else j == it) and e > 0]
            ax.scatter([d for d, _ in q], [e for _, e in q], s=10 if it is None else 14, color=col, marker=mk,
                       label=lab, edgecolors="white", linewidths=0.4, zorder=3 if it is not None else 1)
        ax.set_xscale("log"); ax.set_yscale("log"); _plain_log(ax)
        ax.set_title(g, fontsize=10)
        ax.set_xlabel("batch subspace dimension [measured]")
        ax.grid(True, color="#eeeeee", lw=0.8)
        if i == 0:
            ax.set_ylabel("batch error vs exact, mHa [derived]")
            ax.legend(fontsize=7, frameon=False)
    fig.tight_layout(); fig.savefig(out / "fig_a_error_vs_dim_by_iteration.png", dpi=150); plt.close(fig)
    # F2: N2_2.00 iteration-1 batches: size vs error, split by presence of string 227 (bonding -> antibonding x3)
    q = [r for r in it0_rows if r["g"] == "N2_2.00"]
    if q:
        fig, ax = plt.subplots(figsize=(5.8, 3.8))
        for has, col, mk, lab in ((True, COLORS[0], "o", "contains string 227 (2+3+4 -> 5+6+7)"),
                                  (False, COLORS[1], "s", "missing string 227")):
            s = [r for r in q if (227 in set(r["set"].tolist())) == has]
            ax.scatter([r["strings"] for r in s], [r["err_mha"] for r in s], s=22, color=col, marker=mk,
                       edgecolors="white", linewidths=0.6, label=f"{lab}, n={len(s)}")
        ax.set_xlabel("CI strings per spin in the batch [offline rebuild = recorded]")
        ax.set_ylabel("batch error vs exact, mHa [derived]")
        ax.grid(True, color="#eeeeee", lw=0.8)
        ax.legend(fontsize=8, frameon=False)
        ax.set_title("N2 2.00 A, iteration 1: one string decides ~19 mHa at equal size", fontsize=10)
        fig.tight_layout(); fig.savefig(out / "fig_b_n2_200_key_string.png", dpi=150); plt.close(fig)
    # F3: median gain per core-second by iteration
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    for i, g in enumerate(geoms):
        ts = range(2, 11)
        med = []
        for t in ts:
            v = [c["gain_per_core_s"] for c in cost if c["g"] == g and c["t"] == t and c["gain_per_core_s"] is not None
                 and c["gain_per_core_s"] > 0]
            med.append(median(v) if v else np.nan)
        ax.plot(list(ts), med, color=COLORS[i % 3], marker=MARKERS[i % 3], lw=2, ms=6, mec="white", mew=1.5,
                label=g)
    ax.set_yscale("log"); _plain_log(ax, x=False)
    ax.set_xlabel("iteration")
    ax.set_ylabel("median gain per core-second, mHa/core-s")
    ax.grid(True, color="#eeeeee", lw=0.8)
    ax.legend(fontsize=8, frameon=False)
    ax.set_title("Improvement per measured core-second (positive gains only)", fontsize=10)
    fig.tight_layout(); fig.savefig(out / "fig_c_gain_per_core_second.png", dpi=150); plt.close(fig)


# ------------------------------------------------------------------------------------------------- report
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("grid_dir")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    runs = load_runs(Path(a.grid_dir))
    geoms = sorted({r["g"] for r in runs})
    res = {}
    res["jump"] = recovery_jump(runs)
    res["it_residuals"], pts = it0_residuals(runs)
    it0_rows, mism = rebuild_it0(runs)
    res["it0_rebuilt"], res["it0_mismatch"] = len({r["run"] for r in it0_rows}), mism
    res["quality"], res["pairs"] = quality_beyond_size(it0_rows)
    res["overlaps"] = {f"{k[0]} | {k[1]}": v for k, v in overlaps(it0_rows).items()}
    res["key_strings"] = [key_strings(it0_rows, g) for g in geoms]
    spread = defaultdict(list)
    for r in runs:
        for x in r["its"]:
            if len(x["batch_energies"]) > 1:
                spread[(r["g"], "iteration 1" if x["iteration"] == 0 else "iterations 2-10")].append(
                    (max(x["batch_energies"]) - min(x["batch_energies"])) * 1e3)
    res["batch_spread"] = {f"{g} | {w}": dict(n=len(v), median=median(v), p90=sorted(v)[int(0.9 * len(v))])
                           for (g, w), v in sorted(spread.items())}
    res["recovery"] = recovery_experiment(geoms)
    cost = cost_rows(runs)
    best = {g: min(x["best_err"] for r in runs if r["g"] == g for x in r["its"]) for g in geoms}
    res["reach"] = cost_to_reach(runs, {g: [round(best[g] + d, 1) for d in (10, 5, 3, 2)] for g in geoms})
    res["sensitivity"] = sensitivity(runs)
    by_b = defaultdict(list)
    for c in cost:
        by_b[(c["b"], c["K"])].append(c)
    res["cost_by_bk"] = {f"b={b},K={k}": dict(n=len(v), wall_med=median(c["wall"] for c in v),
                                              core_s_med=median(c["core_s"] for c in v),
                                              prep_share=median(c["prep_s"] / c["wall"] for c in v),
                                              imbalance_med=median(c["imbalance"] for c in v),
                                              loser_share_med=median(c["loser_share"] for c in v))
                         for (b, k), v in sorted(by_b.items())}
    figures(runs, pts, it0_rows, cost, out)
    for r in it0_rows:
        r.pop("set")
    (out / "sqd_behaviour.json").write_text(json.dumps(dict(res, it0_batches=it0_rows), indent=1, default=float))
    print(f"runs {len(runs)}; iteration 0 rebuilt for {res['it0_rebuilt']} runs, {mism} mismatched")
    print(json.dumps({k: res[k] for k in ("key_strings", "batch_spread")}, indent=1, default=float))


if __name__ == "__main__":
    main()
