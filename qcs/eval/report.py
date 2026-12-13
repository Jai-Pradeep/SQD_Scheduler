"""Held-out tables for docs/results/replay_comparison.md, from sweep records (qcs.eval.records). Evaluation only.

Order follows the batch 3 brief: headroom first, then the held-out table, paired ratios, ablation, lambda
sensitivity. Every number is "median [95% bootstrap CI] over seeds". The prose sections (figures, what is validated
vs assumed, live confirmation) are written by hand around these tables.

Equal error, per seed: for each job the target is the WORST final error among the compared policies on that seed
(so every one of them reached it), and separately chemical accuracy (1.6 mHa). Cost = core-seconds (MODELED in
replay) to first reach it, summed over jobs; QPU-seconds (MODELED) likewise. A policy that never reached 1.6 mHa on
some job has cost +inf on that seed ("not reached"); medians and CIs keep it, so misses cannot be hidden.
"""
from __future__ import annotations

import math
import statistics
from collections import defaultdict

from qcs.eval.metrics import CHEMICAL_ACCURACY_MHA
from qcs.eval.oracle import headroom, oracle
from qcs.eval.records import finite, total_cost_at
from qcs.eval.stats import bootstrap_ci, paired_ratio_ci

MAIN = ("tutorial_fixed", "tuned_fixed", "cpu_adaptive", "pollux", "goodput")
ABLATIONS = ("goodput_no_novelty", "goodput_no_batch_value", "goodput_no_stop_rule")
BASELINES = ("tutorial_fixed", "tuned_fixed", "cpu_adaptive", "pollux")


def _ci(values, fmt=".1f") -> str:
    vals = [finite(v) for v in values]
    if not vals:
        return "-"
    p, lo, hi = bootstrap_ci(vals)
    n_inf = sum(math.isinf(v) for v in vals)

    def f(x):
        return "not reached" if math.isinf(x) else format(x, fmt)
    miss = f" ({n_inf}/{len(vals)} seeds not reached)" if n_inf else ""
    return f"{f(p)} [{f(lo)}, {f(hi)}]{miss}"


def by_label_seed(recs: list[dict]) -> dict[str, dict[int, dict]]:
    out: dict[str, dict[int, dict]] = defaultdict(dict)
    for r in recs:
        if "error" not in r:
            out[r["label"]][r["seed"]] = r
    return out


def common_targets(runs: dict[str, dict[int, dict]], labels, seed: int) -> dict[str, float] | None:
    """Per job, the worst final error among `labels` on this seed (None if one of them failed on this seed)."""
    recs = [runs[lb].get(seed) for lb in labels if lb in runs]
    if not recs or any(r is None for r in recs):
        return None
    jobs = sorted(recs[0]["jobs"])
    errs = {j: [r["jobs"][j]["final_error_mha"] for r in recs] for j in jobs}
    if any(e is None for es in errs.values() for e in es):
        return None
    return {j: max(es) for j, es in errs.items()}


def equal_error_costs(runs, labels, seeds, kind="core_s") -> dict[str, dict[int, float]]:
    """{label: {seed: total cost at the common target}} (inf if not reached, which cannot happen for the common
    target by construction unless interpolation rounding bites)."""
    out = {lb: {} for lb in labels if lb in runs}
    for s in seeds:
        tg = common_targets(runs, labels, s)
        if tg is None:
            continue
        for lb in out:
            out[lb][s] = finite(total_cost_at(runs[lb][s], tg, kind=kind))
    return out


def chem_costs(runs, labels, seeds, kind="core_s") -> dict[str, dict[int, float]]:
    out = {}
    for lb in labels:
        if lb not in runs:
            continue
        out[lb] = {}
        for s in seeds:
            r = runs[lb].get(s)
            if r is not None:
                tg = {j: CHEMICAL_ACCURACY_MHA for j in r["jobs"]}
                out[lb][s] = finite(total_cost_at(r, tg, kind=kind))
    return out


def _paired(a: dict[int, float], b: dict[int, float]) -> str:
    seeds = [s for s in sorted(a) if s in b and not (math.isinf(a[s]) and math.isinf(b[s])) and b[s] != 0]
    dropped = len(set(a) & set(b)) - len(seeds)
    if not seeds:
        return "-"
    p, lo, hi = paired_ratio_ci([a[s] for s in seeds], [b[s] for s in seeds])
    note = f" ({dropped} seeds dropped: both missed)" if dropped else ""
    return f"{p:.2f} [{lo:.2f}, {hi:.2f}]{note}"


def heldout_report(recs: list[dict], oracle_recs: list[dict], frozen: dict) -> str:
    runs = by_label_seed(recs)
    seeds = sorted({s for r in runs.values() for s in r})
    failed = [r for r in recs if "error" in r]
    kinds = sorted({j["ref_kind"] for r in recs if "error" not in r for j in r["jobs"].values()})
    jobs = sorted(next(iter(next(iter(runs.values())).values()))["jobs"]) if runs else []
    L = []
    L.append(f"Seeds: {seeds}. Classical time: MODELED (replay). QPU time: MODELED. Errors vs: {', '.join(kinds)}.")
    if "synthetic" in kinds:
        L.append("\n**DRY RUN: errors are against SYNTHETIC limits. These numbers test mechanics only and are not "
                 "results.**")
    if failed:
        L.append(f"\n**{len(failed)} replays failed** (listed at the end).")

    # 1. headroom
    L.append("\n## 1. Headroom: oracle vs tuned fixed (evaluation only)\n")
    tf = frozen["policies"].get("tuned_fixed", {}).get("params")
    if oracle_recs and tf:
        ok = [r for r in oracle_recs if "error" not in r]
        tuned_runs = {s: r for s, r in runs.get("tuned_fixed", {}).items()}
        med_err = {j: statistics.median([finite(r["jobs"][j]["final_error_mha"]) for r in tuned_runs.values()])
                   for j in jobs} if tuned_runs else {}
        rows = []
        for name, targets in (("1.6 mHa", {j: CHEMICAL_ACCURACY_MHA for j in jobs}),
                              ("common: max(1.6, tuned fixed's median final error)",
                               {j: max(CHEMICAL_ACCURACY_MHA, med_err.get(j, 0.0)) for j in jobs})):
            for lam in (0.0, 1.0):
                h = headroom(ok, tf, targets, lam)
                o = oracle(ok, targets, lam)
                hr = "undefined (tuned fixed misses the target)" if h["headroom"] is None else (
                    f"{100 * h['headroom']:.1f}% [{100 * h['ci'][0]:.1f}, {100 * h['ci'][1]:.1f}]"
                    if h["ci"][0] is not None else f"{100 * h['headroom']:.1f}% [CI undefined]")
                tt = "-" if h["tuned_total"] is None else f"{h['tuned_total']:.1f}"
                ot = "-" if h["oracle_total"] is None else f"{h['oracle_total']:.1f}"
                rows.append(f"| {name} | {lam:g} | {tt} | {ot} | {hr} | {100 * h['undefined_frac']:.0f}% |")
                if lam == 1.0 and name == "1.6 mHa":
                    per_job = o["per_job"]
        L.append(f"Fixed grid of {o['n_points']} points run on the held-out workload, {len(seeds)} seeds. "
                 "Cost = median over seeds of core-s + lambda * QPU-s to reach the target, summed over jobs.\n")
        L.append("| target | lambda | tuned fixed | oracle | headroom [95% CI] | resamples where tuned misses |")
        L.append("|---|---|---|---|---|---|")
        L += rows
        L.append("\nOracle's per-job choice (1.6 mHa, lambda = 1):\n")
        for j, v in per_job.items():
            L.append(f"- {j}: {v['params']} (median cost {v['median_cost']})")
        L.append("\nLimitation: per-job settings are picked from shared runs in which every job ran with the same "
                 "point; the oracle ignores how different per-job settings would interfere, so it is slightly "
                 "optimistic. Acceptable for an upper bound.")
    else:
        L.append("Not run (no oracle records or no tuned fixed).")

    # 2. main table
    present = [lb for lb in MAIN + ABLATIONS if lb in runs]
    main = [lb for lb in MAIN if lb in runs]
    eq_core = equal_error_costs(runs, main, seeds, "core_s")
    eq_qpu = equal_error_costs(runs, main, seeds, "qpu_s")
    ch_core = chem_costs(runs, present, seeds, "core_s")
    L.append("\n## 2. Held-out results, median [95% bootstrap CI] over seeds\n")
    L.append("Equal error: per seed and job, the worst final error among the five main policies.\n")
    L.append("| policy | core-s @ equal error | QPU-s @ equal error | core-s @ 1.6 mHa | total core-s | total QPU-s "
             "| shots | mean JCT s | p95 JCT s | makespan s | mean final error mHa |")
    L.append("|---" * 11 + "|")
    for lb in present:
        rs = [runs[lb][s] for s in seeds if s in runs[lb]]
        t = [r["totals"] for r in rs]
        L.append(f"| {lb} | {_ci(eq_core.get(lb, {}).values())} | {_ci(eq_qpu.get(lb, {}).values())} "
                 f"| {_ci(ch_core[lb].values())} | {_ci([x['core_s'] for x in t])} | {_ci([x['qpu_s'] for x in t])} "
                 f"| {_ci([x['shots'] for x in t], '.0f')} | {_ci([x['mean_jct_s'] for x in t])} "
                 f"| {_ci([x['p95_jct_s'] for x in t])} | {_ci([x['makespan_s'] for x in t])} "
                 f"| {_ci([x['mean_error_mha'] for x in t], '.2f')} |")
    L.append("\nPer job: final error (mHa), seeds at or below 1.6 mHa, slowdown (JCT shared / JCT alone).\n")
    L.append("| policy | job | final error mHa | <= 1.6 mHa | slowdown |")
    L.append("|---|---|---|---|---|")
    for lb in present:
        rs = [runs[lb][s] for s in seeds if s in runs[lb]]
        for j in jobs:
            errs = [r["jobs"][j]["final_error_mha"] for r in rs]
            below = sum(e is not None and e <= CHEMICAL_ACCURACY_MHA for e in errs)
            sd = [r["jobs"][j].get("slowdown") for r in rs if r["jobs"][j].get("slowdown") is not None]
            L.append(f"| {lb} | {j} | {_ci(errs, '.2f')} | {below}/{len(rs)} | {_ci(sd, '.2f') if sd else '-'} |")

    # 3. paired ratios
    L.append("\n## 3. Paired ratios goodput / baseline, per seed (median [95% CI]; < 1 = goodput cheaper)\n")
    if "goodput" in runs:
        tot = {lb: {s: r["totals"] for s, r in runs[lb].items()} for lb in present}
        metrics = (("core-s @ equal error", lambda lb: eq_core.get(lb, {})),
                   ("QPU-s @ equal error", lambda lb: eq_qpu.get(lb, {})),
                   ("total core-s", lambda lb: {s: t["core_s"] for s, t in tot[lb].items()}),
                   ("total QPU-s", lambda lb: {s: t["qpu_s"] for s, t in tot[lb].items()}),
                   ("mean JCT", lambda lb: {s: t["mean_jct_s"] for s, t in tot[lb].items()}),
                   ("p95 JCT", lambda lb: {s: t["p95_jct_s"] for s, t in tot[lb].items()}))
        bases = [b for b in BASELINES if b in runs]
        L.append("| metric | " + " | ".join(f"goodput / {b}" for b in bases) + " |")
        L.append("|---" * (len(bases) + 1) + "|")
        for name, get in metrics:
            L.append(f"| {name} | " + " | ".join(_paired(get("goodput"), get(b)) for b in bases) + " |")
    else:
        L.append("goodput not run.")

    # 4. ablation
    L.append("\n## 4. Ablation (frozen parameters, one component off at a time)\n")
    abl = [lb for lb in ABLATIONS if lb in runs]
    if "goodput" in runs and abl:
        grp = ["goodput"] + abl
        eq = equal_error_costs(runs, grp, seeds, "core_s")
        L.append("Equal error here: per seed and job, the worst final error among full goodput and its ablations.\n")
        L.append("| variant | core-s @ equal error | ratio to full goodput | mean final error mHa | "
                 "change in mean final error vs full (mHa) |")
        L.append("|---|---|---|---|---|")
        full_err = {s: r["totals"]["mean_error_mha"] for s, r in runs["goodput"].items()}
        for lb in grp:
            err = {s: r["totals"]["mean_error_mha"] for s, r in runs[lb].items()}
            diff = [err[s] - full_err[s] for s in sorted(err) if s in full_err
                    and err[s] is not None and full_err[s] is not None]
            L.append(f"| {lb} | {_ci(eq[lb].values())} | {'1' if lb == 'goodput' else _paired(eq[lb], eq['goodput'])} "
                     f"| {_ci(err.values(), '.2f')} | {'-' if lb == 'goodput' else _ci(diff, '+.2f')} |")
    else:
        L.append("Not run.")

    # 5. lambda sensitivity (tuning-side winners)
    L.append("\n## 5. Sensitivity to lambda (winners on the tuning split; frozen winners use lambda = "
             f"{frozen.get('lam')})\n")
    L.append("| policy | lambda | winner |")
    L.append("|---|---|---|")
    for lam, ws in frozen.get("sensitivity", {}).items():
        for lb, w in ws.items():
            same = " (same as frozen)" if w["params"] == frozen["policies"].get(lb, {}).get("params") else ""
            L.append(f"| {lb} | {lam} | {w['params']}{same} |")
    if failed:
        L.append("\n## Failed replays\n")
        for r in failed:
            L.append(f"- {r['label']} seed {r['seed']}: {r['error']}")
    return "\n".join(L) + "\n"
