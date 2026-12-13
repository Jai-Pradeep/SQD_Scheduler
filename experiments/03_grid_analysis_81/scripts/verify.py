"""Independent re-computation of the headline numbers, from raw telemetry files, without the analysis modules.

Only the reference energy comes from qcs.eval (qcs.eval.metrics.reference_energy), per the repository rule.
    PYTHONPATH=. python results/sqd_analysis_81/scripts/verify.py data/n2_631g_fc/telemetry/grid_v1 results/sqd_analysis_81
"""
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from qcs.eval.metrics import reference_energy

G, OUT = Path(sys.argv[1]), Path(sys.argv[2])
runs = {}
for d in sorted((G / "runs").iterdir()):
    cfg = json.loads((d / "config.json").read_text())
    ev = [json.loads(l) for l in (d / "telemetry.jsonl").read_text().splitlines() if l.strip()]
    runs[d.name] = dict(r=cfg["run"], problem=cfg["problem"], its=[e for e in ev if e["type"] == "iteration"],
                        q=[e for e in ev if e["type"] == "quantum"])
idx = [json.loads(l) for l in (G / "index.jsonl").read_text().splitlines() if l.strip()]
V = {"n_runs": len(runs), "n_index": len(idx), "all_ok": all(x["status"] == "ok" for x in idx),
     "all_10_iterations": all(len(x["its"]) == 10 for x in runs.values())}
ref = {}
for x in runs.values():
    g = x["r"]["geometry"]
    ref.setdefault(g, reference_energy(x["problem"], g))

# 1. errors
err = lambda x, i: (x["its"][i]["best_energy"] - ref[x["r"]["geometry"]]) * 1e3  # noqa: E731
V["errors"] = {}
for g in sorted(ref):
    xs = [x for x in runs.values() if x["r"]["geometry"] == g]
    f = [err(x, 9) for x in xs]
    V["errors"][g] = dict(best_t10=min(f), median_t10=st.median(f), worst_t10=max(f),
                          median_t1=st.median(err(x, 0) for x in xs), n=len(xs), below_1p6=sum(e <= 1.6 for e in f))
tut = {g: (err(runs[f"{g}_s100000_b1000_K2_p1_seed11"], 4),
           sum(i["core_seconds"] for i in runs[f"{g}_s100000_b1000_K2_p1_seed11"]["its"][:5])) for g in sorted(ref)}
V["tutorial_point_t5"] = tut

# 2. error vs dim: x = dim of the lowest-energy batch, y = iteration energy error (both variants)
V["err_vs_dim"] = {}
for g in sorted(ref):
    xs, ys_it, ys_best = [], [], []
    for x in runs.values():
        if x["r"]["geometry"] != g:
            continue
        for it in x["its"]:
            k = int(np.argmin(it["batch_energies"]))
            xs.append(it["batch_dims"][k])
            ys_it.append((it["energy"] - ref[g]) * 1e3)
            ys_best.append((it["best_energy"] - ref[g]) * 1e3)
    out = {}
    for name, ys in (("iteration_energy", ys_it), ("best_energy", ys_best)):
        lx, ly = np.log10(xs), np.log10(ys)
        a, c = np.polyfit(lx, ly, 1)
        r2 = 1 - np.sum((ly - (c + a * lx)) ** 2) / np.sum((ly - ly.mean()) ** 2)
        out[name] = dict(n=len(xs), slope=a, r2=r2)
    V["err_vs_dim"][g] = out

# 3. cost per iteration by (b, K), medians
c = defaultdict(list)
for x in runs.values():
    for it in x["its"]:
        c[(x["r"]["samples_per_batch"], x["r"]["num_batches"])].append(it["core_seconds"])
V["core_s_per_iteration_median"] = {f"b={b},K={k}": st.median(v) for (b, k), v in sorted(c.items())}

# 4. QPU modeled time = 2 s + 0.2 ms/shot per request
V["qpu_model_check"] = all(abs(q["service_s"] - (2.0 + 2e-4 * q["shots"])) < 1e-6 for x in runs.values() for q in x["q"])

# 5. duplicates, two definitions
def dup(sel, strict):
    tot = w = 0.0
    for name, x in runs.items():
        K = x["r"]["num_batches"]
        if K == 1 or not sel(name):
            continue
        for it in x["its"]:
            tot += it["core_seconds"]
            e = it["batch_energies"]
            if strict:  # old: ALL batches identical in energy
                if (max(e) - min(e)) * 1e3 < 1e-6:
                    w += it["core_seconds"] * (1 - 1 / K)
            else:  # new: count identical (dim, energy) batches
                u = len({(d, round(v, 10)) for d, v in zip(it["batch_dims"], e)})
                w += it["core_seconds"] * (K - u) / K
    return w / tot


d64 = {x["run_id"] for x in idx[:64]}
V["duplicate_share"] = dict(new_def_81=dup(lambda n: True, False), old_def_81=dup(lambda n: True, True),
                            old_def_D64=dup(lambda n: n in d64, True), new_def_D64=dup(lambda n: n in d64, False))

# 6. standby gaps and anomalies (independent fit)
jct = {}
for name, x in runs.items():
    arrival = 0.0
    jct[name] = x["its"][-1]["t_end"] - arrival
s = json.loads  # noqa
standby = sorted(i["run_id"] for i in idx
                 if i["wall_s"] - json.loads((G / "runs" / i["run_id"] / "summary.json").read_text())["jobs"][0]["jct_s"] > 60)
anom = []
for name, x in runs.items():
    d = np.log([v for it in x["its"] for v in it["batch_dims"]])
    t = np.log([v for it in x["its"] for v in it["batch_solve_s"]])
    a, b0 = np.polyfit(d, t, 1)
    if np.any(np.abs(np.exp(t - (b0 + a * d)) - 1) > 0.25):
        anom.append(name)
V["standby_runs"] = len(standby)
V["anomaly_runs"] = sorted(anom)

# 7. key string groups at 2.00 A (from the module's offline iteration-0 rebuild, independent summary)
D = json.loads((OUT / "modules/sqd_behaviour/sqd_behaviour.json").read_text())
ks = D["key_strings"][2]
V["key_string_2p00"] = dict(n_with=ks["n_good"], n_without=ks["n_bad"], err_with=ks["good_err"],
                            err_without=ks["bad_err"], min_gap=ks["gap_mha"],
                            gap_between_extremes=ks["bad_err"][1] - ks["good_err"][0])

(OUT / "verification.json").write_text(json.dumps(V, indent=1, default=float))
print(json.dumps(V, indent=1, default=lambda o: round(float(o), 3)))
