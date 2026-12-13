"""Headroom with per-geometry relative targets (replaces the single absolute target shared by all geometries).

STATUS: written by Dev A (Jai, with Claude Code) for the grid_v1 analysis, 2026-12-12/13. NOT yet reviewed by
Dev B, who owns qcs/eval (docs/ARCHITECTURE.md). Results from this module are analysis outputs, not reviewed code.

  python -m qcs.eval.relative_targets data/n2_631g_fc/telemetry/grid_v1 --out results/analysis_prelim

Why: with one absolute target, the geometry with the highest error floor (N2_2.00, ~36 mHa) decides which targets
are common, and those targets are trivial for the others. Here each geometry gets its own target:
  "best+D":  err <= (lowest error seen for that geometry in the grid) + D mHa
  "frac f":  err <= best + (1 - f) * (median iteration-1 error - best), i.e. a fraction f of the improvement
             from a typical first iteration to the best seen.
These target DEFINITIONS use the reference energy and the whole grid. They are evaluation yardsticks only; no
tier is allowed to see them at run time except through the in-sample selection noted below.

Tiers (same as headroom.py):
  1 offline per-geometry oracle   [offline; reference-informed; NOT implementable; upper bound]
  2 best shared fixed setting     [implementable; chosen in-sample; plus leave-one-geometry-out]
  3 shared setting + observable stopping rule [implementable; telemetry only at run time; delta chosen in-sample;
    replayed on recorded runs]
Caveat: 'best' per geometry is the minimum over many single-seed points, so it is biased low (lucky runs);
targets close to it (small D, f near 1) are partly targets on noise.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import median

from qcs.eval.headroom import (METRICS, STOP_DELTAS_MHA, by_geometry, cfg_key, fmt_cfg, load_grid, md_table,
                               observable_stop, run_curves)

DELTAS = [1.0, 2.0, 3.0, 5.0]
FRACS = [0.5, 0.75, 0.9]


def targets_for(G):
    out = {}
    for g, pts in G.items():
        best = min(p["err_mha"] for p in pts.values())
        start = median(p["err_mha"] for p in pts.values() if p["t"] == 1)
        for d in DELTAS:
            out.setdefault(f"best+{d:g}", {})[g] = best + d
        for f in FRACS:
            out.setdefault(f"frac {f:g}", {})[g] = best + (1 - f) * (start - best)
    return out


def tiers(G, curves, metric, tg):
    f = METRICS[metric][0]
    geoms = list(G)
    oracle = {}
    for g in geoms:
        feas = [p for p in G[g].values() if p["err_mha"] <= tg[g]]
        if not feas:
            return None
        oracle[g] = min(feas, key=f)
    common = set.intersection(*(set(G[g]) for g in geoms))
    ok = [c for c in common if all(G[g][c]["err_mha"] <= tg[g] for g in geoms)]
    res = dict(oracle=oracle, oracle_cost=sum(f(p) for p in oracle.values()), shared=None)
    if ok:
        c = min(ok, key=lambda c: sum(f(G[g][c]) for g in geoms))
        res.update(shared=c, fixed_cost=sum(f(G[g][c]) for g in geoms))
        loo = {}
        for h in geoms:
            rest = [g for g in geoms if g != h]
            cand = [c for c in common if all(G[g][c]["err_mha"] <= tg[g] for g in rest)]
            if cand:
                c2 = min(cand, key=lambda c: sum(f(G[g][c]) for g in rest))
                loo[h] = dict(cfg=c2, met=G[h][c2]["err_mha"] <= tg[h], err=G[h][c2]["err_mha"])
            else:
                loo[h] = None
        res["loo"] = loo
    best3 = None
    for sbk in {k[1:] for k in curves}:
        for d in STOP_DELTAS_MHA:
            picks = {}
            for g in geoms:
                c = curves.get((g, *sbk))
                if not c:
                    break
                p, fired = observable_stop(c, d)
                if (not fired and c[-1]["run_stop"] == "timeout") or p["err_mha"] > tg[g]:
                    break
                picks[g] = p
            else:
                cost = sum(f(p) for p in picks.values())
                if best3 is None or cost < best3[0]:
                    best3 = (cost, (*sbk, d), picks)
    res["tier3"] = best3
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("grid_dir")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    points, runs, _, _, manifest = load_grid(Path(a.grid_dir))
    G, curves = by_geometry(points), run_curves(points)
    geoms = list(G)
    T = targets_for(G)
    L = [f"# Headroom at per-geometry relative targets ({len(runs)}/{manifest['n_runs']} runs; "
         f"{'COMPLETE' if len(runs) >= manifest['n_runs'] else 'PRELIMINARY'})\n",
         "Tier 1 = offline per-geometry oracle: **uses the reference energy, not implementable, an upper bound**. "
         "Tier 2 = best shared fixed setting (implementable, chosen in-sample). Tier 3 = shared setting + "
         "observable stopping rule (implementable, telemetry only at run time; replayed). Targets are "
         "evaluation-only yardsticks built from the reference and the whole grid.\n",
         "**Targets used (mHa)**\n",
         md_table(["target"] + geoms, [[k] + [f"{v[g]:.2f}" for g in geoms] for k, v in T.items()]) + "\n"]
    out_rows = []
    for metric in ("core_s", "qpu_s", "time_to_result_s"):
        rows = []
        for name, tg in T.items():
            r = tiers(G, curves, metric, tg)
            if r is None:
                rows.append([name, "unreachable for some geometry", "-", "-", "-", "-", "-"])
                continue
            o = r["oracle_cost"]
            if r["shared"] is None:
                t2 = "no shared setting meets all targets"
                hr = loo = "-"
                fc = None
            else:
                fc = r["fixed_cost"]
                t2 = f"{fc:.0f} ({fmt_cfg(r['shared'])})"
                hr = f"**{100 * (1 - o / fc):.0f}%**"
                loo = "; ".join(f"{g}: " + ("no candidate" if v is None else
                                            ("met" if v["met"] else f"MISSED ({v['err']:.1f})"))
                                for g, v in r["loo"].items())
            if r["tier3"] is None:
                t3 = rec = "no setting meets all targets"
            else:
                c3, (s, b, k, d), picks = r["tier3"]
                t3 = f"{c3:.0f} ({s // 1000}k, b={b}, K={k}, delta={d}; stop t=" + \
                     "/".join(str(picks[g]["t"]) for g in geoms) + ")"
                rec = "-" if fc is None or fc <= o else f"{100 * (fc - c3) / (fc - o):.0f}%"
            rows.append([name, f"{o:.0f}", t2, hr, loo, t3, rec])
            out_rows.append(dict(metric=metric, target=name, tier1=o, tier2=fc,
                                 tier3=None if r["tier3"] is None else r["tier3"][0],
                                 oracle={g: fmt_cfg(cfg_key(p)) for g, p in r["oracle"].items()}))
        L.append(f"## Cost metric: {METRICS[metric][1]}\n")
        L.append(md_table(["target", "tier 1 total (offline oracle, not implementable)", "tier 2 total (shared fixed)",
                           "headroom 1 vs 2 (in-sample)", "LOO tier-2 on held geometry",
                           "tier 3 total (telemetry-only stopping)", "share of headroom recovered by tier 3"],
                          rows) + "\n")
    L.append("## Caveats\n- One seed per configuration; 'best' per geometry is biased low, so targets near it "
             "reward lucky runs.\n- 3 geometries of one molecule; in-sample selection for tiers 2 and 3; LOO uses "
             "2 geometries to pick a setting.\n- Single-job runs; no contention.\n")
    (out_dir / "relative_targets.md").write_text("\n".join(L))
    (out_dir / "relative_targets.json").write_text(json.dumps(out_rows, indent=1))
    print(f"wrote {out_dir}/relative_targets.md ({len(runs)} runs)")


if __name__ == "__main__":
    main()
