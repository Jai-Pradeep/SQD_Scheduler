"""Replay-vs-live validation on real 16-orbital grid telemetry (Dev B's simulator, unmodified). Read-only.

  python scripts/replay_validate.py data/n2_631g_fc/telemetry/grid_v1 [out.json]

VERSION 0: produced the evidence in docs/replay_calibration_plan.md §1. It is NOT yet the §4/§5 evaluation (no
F1/F2 folds, no Kendall tau, no timing flag), and its energy line measures replay's gain from the LIVE iteration-0
energy, which §4.3 replaces with each side's own iteration 0 plus a separate level error. To be extended to §4.

For every completed grid run: replay it with FixedPolicy at the same (shots, b, K), energy="recorded" built from all
OTHER runs (the replayed run is excluded: out-of-sample), and compare per iteration with the live recording:
  strings  = CI strings per spin (mean over batches)          [live: measured | replay: simulated]
  energy   = best energy, relative to the live iteration-0 value, mHa
  core_s   = cumulative ALLOCATED core-seconds (cores reserved x time held; not CPU time)
                                                               [live: measured | replay: modeled]
Also measures from live telemetry the per-batch overhead (allocated time beyond the measured solve) and prep_s.
In energy="recorded" mode replay already derives both from the recorded telemetry (qcs/sim/energy.py); the
0.4 s / 0.1 s fixture defaults apply only in synthetic mode.
No reference energies are read (energies are compared live vs replay only).
"""
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

from qcs.policies.fixed import FixedPolicy
from qcs.quantum import QPUConfig
from qcs.sim.replay import Replay, ReplayConfig, ReplayJob

GRID = Path(sys.argv[1])
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else None
runs = sorted(p for p in (GRID / "runs").iterdir() if not p.name.startswith("."))


def its(p):
    return [x for x in map(json.loads, (p / "telemetry.jsonl").read_text().splitlines()) if x["type"] == "iteration"]


rows, overhead, prep = [], defaultdict(list), defaultdict(list)
for p in runs:
    r = json.loads((p / "config.json").read_text())["run"]
    live = its(p)
    for x in live:
        held = x["core_seconds"] / x["threads_per_batch"]
        overhead[r["geometry"]].append((held - sum(x["batch_solve_s"])) / len(x["batch_solve_s"]))
        prep[r["geometry"]].append(x["prep_s"])
    others = [str(q) for q in runs if q != p]
    cfg = ReplayConfig(total_cores=4, mem_budget_mb=5000, qpu=QPUConfig(overhead_s=2.0, per_shot_s=2e-4),
                       max_iterations_per_job=10, energy="recorded", telemetry=others, seed=0)
    pol = FixedPolicy(initial_shots=r["shots"], samples_per_batch=r["samples_per_batch"],
                      num_batches=r["num_batches"], iterations=10)
    try:
        rep = Replay(cfg, [ReplayJob(r["geometry"], "n2_631g_fc", r["geometry"], 0.0, 11)], pol, None)
        rep.run()
        sim = [x for x in rep.telemetry() if x["type"] == "iteration"]
    except Exception as e:  # noqa: BLE001
        rows.append(dict(run=p.name, error=repr(e)))
        print("ERROR", p.name, repr(e))
        continue
    e0 = live[0]["best_energy"]
    n = min(len(live), len(sim))
    row = dict(run=p.name, geometry=r["geometry"], shots=r["shots"], b=r["samples_per_batch"], K=r["num_batches"],
               n_live=len(live), n_replay=len(sim),
               strings_ratio=[round(sum(s["batch_strings"]) / len(s["batch_strings"]) /
                                    (sum(l["batch_strings"]) / len(l["batch_strings"])), 3)
                              for l, s in zip(live[:n], sim[:n])],
               live_gain_mha=[round((e0 - l["best_energy"]) * 1e3, 2) for l in live[:n]],
               replay_gain_mha=[round((e0 - s["best_energy"]) * 1e3, 2) for s in sim[:n]],
               core_s_ratio=round(sum(s["core_seconds"] for s in sim[:n]) / sum(l["core_seconds"] for l in live[:n]), 3),
               jct_ratio=round(sim[n - 1]["t_end"] / live[n - 1]["t_end"], 3))
    rows.append(row)

ok = [r for r in rows if "error" not in r]
print(f"runs {len(rows)}, replayed {len(ok)}, errors {len(rows) - len(ok)}\n")
print("strings ratio replay/live (median over runs) by iteration, per geometry:")
for g in sorted({r["geometry"] for r in ok}):
    rr = [r for r in ok if r["geometry"] == g]
    print(f"  {g}: " + " ".join(f"{median(r['strings_ratio'][t] for r in rr if len(r['strings_ratio']) > t):.2f}"
                                for t in range(10)))
print("\ngain over iteration 0 at t=10, mHa: live vs replay (median [min, max]) per geometry:")
for g in sorted({r["geometry"] for r in ok}):
    rr = [r for r in ok if r["geometry"] == g]
    lv = [r["live_gain_mha"][-1] for r in rr]
    rp = [r["replay_gain_mha"][-1] for r in rr]
    d = [b - a for a, b in zip(lv, rp)]
    print(f"  {g}: live {median(lv):.1f} [{min(lv):.1f},{max(lv):.1f}]  replay {median(rp):.1f} "
          f"[{min(rp):.1f},{max(rp):.1f}]  replay-live {median(d):+.1f} [{min(d):+.1f},{max(d):+.1f}]")
print("\ncore-s and JCT ratio replay/live (median [min, max]) by (b, K):")
for key in sorted({(r["b"], r["K"]) for r in ok}):
    rr = [r for r in ok if (r["b"], r["K"]) == key]
    c, j = [r["core_s_ratio"] for r in rr], [r["jct_ratio"] for r in rr]
    print(f"  b={key[0]:>4} K={key[1]}: core-s {median(c):.2f} [{min(c):.2f},{max(c):.2f}]  "
          f"JCT {median(j):.2f} [{min(j):.2f},{max(j):.2f}]  (n={len(rr)})")
print("\nlive per-batch overhead beyond solve (s) and prep_s (s), median [p10, p90] per geometry:")
for g in sorted(overhead):
    o, q = sorted(overhead[g]), sorted(prep[g])
    pct = lambda v, f: v[int(f * (len(v) - 1))]  # noqa: E731
    print(f"  {g}: overhead {median(o):.2f} [{pct(o, .1):.2f},{pct(o, .9):.2f}]  "
          f"prep {median(q):.2f} [{pct(q, .1):.2f},{pct(q, .9):.2f}]")
if OUT:
    OUT.write_text(json.dumps(rows, indent=1))
    print(f"\nwrote {OUT}")
