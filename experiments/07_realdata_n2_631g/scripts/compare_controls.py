"""Side-by-side: hardware run vs Control A (matched random) vs Control B (reversed). Evaluation only (FCI)."""
import json
from pathlib import Path

R = Path(__file__).resolve().parents[1]
FCI = -109.10288938  # published, energies_n2_6-31g.txt row 1.00
RUNS = [("hardware", "run_main"), ("A_random", "ctrlA_random"), ("B_reversed", "ctrlB_reversed")]

data = {}
for name, d in RUNS:
    its = [json.loads(x) for x in (R / "results" / d / "iterations.jsonl").read_text().splitlines() if x.strip()]
    summ = json.loads((R / "results" / d / "summary.json").read_text())
    data[name] = dict(status=summ["status"], iterations=[dict(
        it=x["iteration"] + 1, err_mha=1000 * (x["best_energy"] - FCI), energy=x["energy"], best=x["best_energy"],
        strings=x["strings_postcap"][0], dim=x["dim_postcap"][0], dim_precap=x["recovery"]["dim_precap"][0],
        raw_valid=x["recovery"]["n_raw_valid"], recovered_unique=x["recovery"]["n_recovered_unique"],
        recovered_all_valid=x["recovery"]["recovered_all_valid"], carry_out=x["batches"][0]["carryover_out"],
        solve_s=x["batches"][0]["solve_s"], cpu_s=x["batches"][0]["cpu_s"], prep_s=x["prep_s"],
        rss_mb=x["batches"][0]["worker_peak_rss_mb"]) for x in its])
    r = data[name]["iterations"]
    data[name]["totals"] = dict(final_err_mha=r[-1]["err_mha"], final_dim=r[-1]["dim"], final_strings=r[-1]["strings"],
                                solve_s=sum(x["solve_s"] for x in r), cpu_s=sum(x["cpu_s"] for x in r),
                                prep_s=sum(x["prep_s"] for x in r), max_rss_mb=max(x["rss_mb"] for x in r),
                                iterations=len(r))
(R / "results/controls_comparison.json").write_text(json.dumps(data, indent=1))

print("totals:")
for k, v in data.items():
    print(f"  {k:11s} {v['status']:9s}", {a: round(b, 2) if isinstance(b, float) else b for a, b in v["totals"].items()})
print("\nerror vs FCI (mHa) | strings/spin | d | CPU s, per iteration")
print("it " + "".join(f"{k:>34s}" for k in data))
n = max(len(v["iterations"]) for v in data.values())
for i in range(n):
    cells = []
    for v in data.values():
        x = v["iterations"][i] if i < len(v["iterations"]) else None
        cells.append(f"{x['err_mha']:7.2f} {x['strings']:5d} {x['dim']:8d} {x['cpu_s']:6.1f}" if x else " " * 30)
    print(f"{i + 1:2d} " + "".join(f"{c:>34s}" for c in cells))
print("\nrecovery: raw valid / distinct recovered (min-max) / all valid")
for k, v in data.items():
    r = v["iterations"]
    print(f"  {k:11s} {r[0]['raw_valid']} / {min(x['recovered_unique'] for x in r)}-"
          f"{max(x['recovered_unique'] for x in r)} / {all(x['recovered_all_valid'] for x in r)}")
