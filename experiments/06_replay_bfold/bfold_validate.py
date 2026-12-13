"""Replay b-fold validation (plan docs/replay_calibration_plan.md §3-§5). See PROTOCOL.md (written first).

Usage: python bfold_validate.py <grid runs dir> <out dir>      (cwd = a worktree with data/n2_631g_fc/pools)
Uses no reference energies. Replay code is imported unmodified.
"""
from __future__ import annotations

import json
import statistics as st
import sys
import time
from pathlib import Path

from scipy.stats import kendalltau

from qcs.policies import get_policy
from qcs.quantum import QPUConfig
from qcs.sim.replay import Replay, ReplayConfig, ReplayJob

FOLDS = {"F1": ({500, 2000}, {1000}), "F2": ({1000}, {500, 2000})}


def load(run: Path):
    cfg = json.loads((run / "config.json").read_text())
    summ = json.loads((run / "summary.json").read_text())
    its = [json.loads(x) for x in (run / "telemetry.jsonl").read_text().splitlines() if x.strip()]
    its = sorted((x for x in its if x["type"] == "iteration"), key=lambda x: x["iteration"])
    return cfg, summ, its


def replay_run(run: Path, calib: list[Path]):
    cfg, summ, _ = load(run)
    pol = dict(cfg["policy"]); name = pol.pop("name")
    jobs = [ReplayJob(j["job_id"], j["problem"], j["pool"], j["arrival_s"], seed=cfg["run"]["seed"])
            for j in summ["jobs"]]
    rt = cfg["runtime"]
    rc = ReplayConfig(total_cores=rt["total_cores"], mem_budget_mb=rt["mem_budget_mb"], qpu=QPUConfig(**cfg["qpu"]),
                      max_iterations_per_job=cfg["iterations"], max_wall_s=rt["max_wall_s"] * 10, seed=0,
                      energy="recorded", telemetry=[str(c) for c in calib], uncovered="flag")
    rep = Replay(rc, jobs, get_policy(name, **pol))
    rsum = rep.run()
    rits = sorted((x for x in rep.telemetry() if x["type"] == "iteration"), key=lambda x: x["iteration"])
    return rsum, rits


def compare(run: Path, calib: list[Path]) -> dict:
    cfg, lsum, lits = load(run)
    rsum, rits = replay_run(run, calib)
    lj, rj = lsum["jobs"][0], rsum["jobs"][0]
    rho = []
    for t, lx in enumerate(lits):
        rx = rits[t] if t < len(rits) else None
        sl = st.fmean(lx["batch_strings"])
        sr = st.fmean(rx["batch_strings"]) if rx and rx["batch_strings"] else 0.0
        rho.append(sr / sl if (rx is not None and sr > 0) else None)  # None = failure (missing / zero)
    gl = 1000 * (lits[0]["best_energy"] - lits[-1]["best_energy"])
    gr = 1000 * (rits[0]["best_energy"] - rits[min(len(lits), len(rits)) - 1]["best_energy"]) if rits else None
    r = cfg["run"]
    return dict(run=run.name, geom=r["geometry"], shots=r["shots"], b=r["samples_per_batch"], K=r["num_batches"],
                n_live_it=len(lits), n_rep_it=len(rits), rho=rho,
                core_live=lj["core_seconds"], core_rep=rj["core_seconds"], c=rj["core_seconds"] / lj["core_seconds"],
                jct_live=lj["jct_s"], jct_rep=rj["jct_s"], j=rj["jct_s"] / lj["jct_s"],
                G_live=gl, G_rep=gr, dG=None if gr is None else gr - gl,
                dE0=1000 * abs(rits[0]["best_energy"] - lits[0]["best_energy"]) if rits else None,
                below=rj.get("batches_below_coverage", 0), above=rj.get("batches_above_coverage", 0),
                d_range=rj.get("recorded_d_range"))


def inside(x, lo, hi):
    return x is not None and lo <= x <= hi


def evaluate(rows: list[dict]) -> dict:
    out = {}
    n_t = max(r["n_live_it"] for r in rows)
    # C1
    med_t = []
    for t in range(n_t):
        vals = [r["rho"][t] for r in rows]
        ok = [v for v in vals if v is not None]
        med_t.append(st.median(ok) if ok else None)
    all_rho = [v for r in rows for v in r["rho"]]
    missing = sum(v is None for v in all_rho) + sum(max(0, r["n_live_it"] - r["n_rep_it"]) for r in rows)
    c1_med = all(inside(m, 0.90, 1.10) for m in med_t)
    c1_all = all(inside(v, 0.80, 1.20) for v in all_rho)
    out["C1"] = dict(pass_=c1_med and c1_all and missing == 0, median_rho_by_t=[round(m, 3) for m in med_t],
                     rho_min=round(min(v for v in all_rho if v is not None), 3),
                     rho_max=round(max(v for v in all_rho if v is not None), 3),
                     n_rho_outside_0p8_1p2=sum(not inside(v, 0.8, 1.2) for v in all_rho), n_rho=len(all_rho),
                     missing=missing)
    # C2
    cells = {}
    for r in rows:
        cells.setdefault((r["b"], r["K"]), []).append(r)
    c2_cells, c2_ok = {}, True
    for k, rs in sorted(cells.items()):
        mc, mj = st.median(x["c"] for x in rs), st.median(x["j"] for x in rs)
        ok = (inside(mc, .85, 1.15) and inside(mj, .85, 1.15)
              and all(inside(x["c"], .7, 1.3) and inside(x["j"], .7, 1.3) for x in rs))
        c2_ok &= ok
        c2_cells[f"b{k[0]}_K{k[1]}"] = dict(median_c=round(mc, 3), median_j=round(mj, 3),
                                            c_range=[round(min(x["c"] for x in rs), 3), round(max(x["c"] for x in rs), 3)],
                                            j_range=[round(min(x["j"] for x in rs), 3), round(max(x["j"] for x in rs), 3)],
                                            n=len(rs), pass_=ok)
    out["C2"] = dict(pass_=c2_ok, cells=c2_cells)
    # C3
    tau = kendalltau([r["core_live"] for r in rows], [r["core_rep"] for r in rows], variant="b")
    disc = []
    for a in range(len(rows)):
        for b2 in range(a + 1, len(rows)):
            x, y = rows[a], rows[b2]
            sl = (x["core_live"] - y["core_live"]); sr = (x["core_rep"] - y["core_rep"])
            if sl * sr < 0:
                mat = abs(sl) / min(x["core_live"], y["core_live"]) > 0.10
                disc.append(dict(pair=[x["run"], y["run"]], live=[round(x["core_live"], 1), round(y["core_live"], 1)],
                                 replay=[round(x["core_rep"], 1), round(y["core_rep"], 1)], material=mat))
    out["C3"] = dict(pass_=bool(tau.statistic >= 0.70), tau_b=round(float(tau.statistic), 3), n_cells=len(rows),
                     discordant=disc)
    # E1
    adg = [abs(r["dG"]) for r in rows if r["dG"] is not None]
    de0 = [r["dE0"] for r in rows if r["dE0"] is not None]
    out["E1"] = dict(pass_=bool(adg and st.median(adg) <= 2.0 and st.median(de0) <= 2.0),
                     median_abs_dG=round(st.median(adg), 2), median_dG=round(st.median(r["dG"] for r in rows), 2),
                     dG_range=[round(min(r["dG"] for r in rows), 2), round(max(r["dG"] for r in rows), 2)],
                     median_dE0=round(st.median(de0), 2), share_abs_dG_gt5=round(sum(v > 5 for v in adg) / len(adg), 3))
    out["E2"] = "not evaluated (deferred: pre-registration target not approved)"
    cost_ok = out["C1"]["pass_"] and out["C2"]["pass_"] and out["C3"]["pass_"]
    out["outcome"] = ("C (exploratory only)" if not cost_ok else
                      ("B (cost only)" if not out["E1"]["pass_"] else "C1-C3 and E1 pass; E2 pending"))
    out["coverage"] = dict(runs_with_uncovered=sum(bool(r["below"] or r["above"]) for r in rows),
                           batches_below=sum(r["below"] for r in rows), batches_above=sum(r["above"] for r in rows))
    return out


def main():
    runs_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    runs = sorted(p for p in runs_dir.iterdir() if (p / "summary.json").exists())
    meta = {p: json.loads((p / "config.json").read_text())["run"] for p in runs}
    result = {}
    for fold, (cal_b, val_b) in FOLDS.items():
        rows = []
        t0 = time.time()
        for v in runs:
            mv = meta[v]
            if mv["samples_per_batch"] not in val_b:
                continue
            calib = [p for p in runs if meta[p]["geometry"] == mv["geometry"] and meta[p]["samples_per_batch"] in cal_b]
            assert v not in calib and all(meta[p]["samples_per_batch"] not in val_b for p in calib)
            rows.append(compare(v, calib))
            print(fold, v.name, f"c={rows[-1]['c']:.2f} rho_last={rows[-1]['rho'][-1]}", flush=True)
        (out / f"{fold}_rows.json").write_text(json.dumps(rows, indent=1))
        result[fold] = {g: evaluate([r for r in rows if r["geom"] == g]) for g in sorted({r["geom"] for r in rows})}
        print(fold, "done in", round(time.time() - t0), "s", flush=True)
    (out / "results.json").write_text(json.dumps(result, indent=1))
    for fold, gs in result.items():
        for g, res in gs.items():
            print(fold, g, res["outcome"], {k: res[k]["pass_"] for k in ("C1", "C2", "C3", "E1")})


if __name__ == "__main__":
    main()
