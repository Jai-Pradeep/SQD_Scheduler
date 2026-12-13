"""Compare the run with the published values (evaluation only; reference energies are not used by the run).

Published (jrm874/sqd_data_repository @ 865bd762, label 1.0 = 1.0975 A):
  hardware SQD, d ~ 4M, qiskit-addon-sqd 0.1.0, settings not published: sqd_energies_d-4M.txt
  FCI and RHF: energies_n2_6-31g.txt; noiseless LUCJ SQD: numerics/N2_6-31G_noiseless_LUCJ/energies.txt
"""
import json
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
run = R / "results" / (sys.argv[1] if len(sys.argv) > 1 else "run_main")


def row(path, label, col):
    for line in (R / "downloads" / path).read_text().splitlines():
        f = line.split()
        try:
            if abs(float(f[0]) - label) < 1e-9:
                return float(f[col])
        except (ValueError, IndexError):
            continue
    raise KeyError(path)


pub = dict(hardware_d4M=row("sqd_energies_d-4M.txt", 1.0, 1), fci=row("energies_n2_6-31g.txt", 1.0, 5),
           rhf=row("energies_n2_6-31g.txt", 1.0, 1), noiseless_lucj=row("noiseless_LUCJ_energies.txt", 1.0, 1))
its = [json.loads(x) for x in (run / "iterations.jsonl").read_text().splitlines() if x.strip()]
rows = []
for x in its:
    b = x["batches"][0]
    rows.append(dict(it=x["iteration"] + 1, strings=x["strings_postcap"][0], strings_precap=x["recovery"]["strings_precap"][0],
                     dim=x["dim_postcap"][0], dim_precap=x["recovery"]["dim_precap"][0], carry_in=x["carryover_in"],
                     carry_out=b["carryover_out"], recovered_unique=x["recovery"]["n_recovered_unique"],
                     energy=x["energy"], best=x["best_energy"], err_vs_fci_mha=1000 * (x["best_energy"] - pub["fci"]),
                     solve_s=b["solve_s"], cpu_s=b["cpu_s"], prep_s=x["prep_s"], rss_mb=b["worker_peak_rss_mb"]))
final = its[-1]["best_energy"]
out = dict(published=pub,
           published_hw_error_vs_fci_mha=1000 * (pub["hardware_d4M"] - pub["fci"]),
           published_noiseless_error_vs_fci_mha=1000 * (pub["noiseless_lucj"] - pub["fci"]),
           ours_final_best=final, ours_error_vs_fci_mha=1000 * (final - pub["fci"]),
           ours_minus_published_hw_mha=1000 * (final - pub["hardware_d4M"]),
           ours_below_rhf_mha=1000 * (pub["rhf"] - final),
           totals=dict(solve_s=sum(r["solve_s"] for r in rows), cpu_s=sum(r["cpu_s"] for r in rows),
                       prep_s=sum(r["prep_s"] for r in rows), max_rss_mb=max(r["rss_mb"] for r in rows)),
           per_iteration=rows)
(run / "comparison.json").write_text(json.dumps(out, indent=1))
print(json.dumps({k: v for k, v in out.items() if k != "per_iteration"}, indent=1))
print("it strings(pre) dim(pre) carry_in/out recUniq  E_best  err_mHa  solve_s cpu_s prep_s rssMB")
for r in rows:
    print(f"{r['it']:2d} {r['strings']:5d}({r['strings_precap']:5d}) {r['dim']:9d}({r['dim_precap']:9d}) "
          f"{r['carry_in']:4d}/{r['carry_out']:4d} {r['recovered_unique']:6d} {r['best']:.6f} {r['err_vs_fci_mha']:7.2f} "
          f"{r['solve_s']:7.1f} {r['cpu_s']:6.1f} {r['prep_s']:5.1f} {r['rss_mb']:6.0f}")
