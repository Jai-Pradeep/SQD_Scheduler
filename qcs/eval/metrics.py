"""Per-run metrics table. Reads results/<run>/summary.json and the reference energies.

  python -m qcs.eval.metrics results/<run_dir> [more run dirs ...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from qcs import DATA

CHEMICAL_ACCURACY_MHA = 1.6


def reference_energy(problem: str, pool: str) -> float | None:
    f = DATA / problem / "ref" / f"{pool}.json"
    return json.loads(f.read_text())["e_ref"] if f.exists() else None


def job_reference(job: dict) -> tuple[float | None, str]:
    """(energy errors are measured against, its kind). A synthetic replay carries its own made-up limit, which is
    used instead of the FCI reference (its energies are not the molecule's)."""
    if job.get("synthetic_limit") is not None:
        return job["synthetic_limit"], "synthetic"
    ref = reference_energy(job["problem"], job["pool"])
    return ref, ("fci" if ref is not None else "none")


def p95(xs: list[float]) -> float | None:
    if not xs:
        return None
    xs = sorted(xs)
    return xs[min(len(xs) - 1, max(0, int(round(0.95 * (len(xs) - 1)))))]


def evaluate(run_dir: Path) -> dict:
    return evaluate_summary(json.loads((Path(run_dir) / "summary.json").read_text()), str(run_dir))


def evaluate_summary(s: dict, run: str = "<in memory>") -> dict:
    """evaluate() on a summary dict (e.g. the return value of Replay.run()), without a run directory."""
    rows = []
    for j in s["jobs"]:
        ref, kind = job_reference(j)
        err = None if ref is None or j["best_energy"] is None else (j["best_energy"] - ref) * 1e3
        rows.append({**j, "e_ref": ref, "ref_kind": kind, "error_mha": err,
                     "chem_acc": None if err is None else err <= CHEMICAL_ACCURACY_MHA})
    jct = [r["jct_s"] for r in rows if r["jct_s"] is not None]
    totals = dict(
        policy=s["policy"], mode=s.get("mode", "live"), makespan_s=s["makespan_s"],
        mean_jct_s=sum(jct) / len(jct) if jct else None, p95_jct_s=p95(jct),
        qpu_wait_s=sum(r["qpu_wait_s"] for r in rows),
        core_seconds=sum(r["core_seconds"] for r in rows), qpu_service_s=sum(r["qpu_service_s"] for r in rows),
        shots=sum(r["shots"] for r in rows), peak_mem_mb=max((r["peak_mem_mb"] for r in rows), default=0.0),
        mean_error_mha=(sum(r["error_mha"] for r in rows if r["error_mha"] is not None) /
                        max(1, sum(r["error_mha"] is not None for r in rows))),
    )
    return dict(run=run, jobs=rows, totals=totals)


def _f(x, fmt):
    if x is None:
        width = "".join(c for c in fmt.split(".")[0] if c.isdigit())
        return "-".rjust(int(width) if width else 1)
    return format(x, fmt)


def print_table(ev: dict) -> None:
    kinds = {r["ref_kind"] for r in ev["jobs"]}
    note = "  [replay: classical times MODELED]" if ev["totals"]["mode"] == "replay" else ""
    if "synthetic" in kinds:
        note += "  [errors vs SYNTHETIC limit, not FCI]"
    print(f"\n== {ev['run']}  (policy: {ev['totals']['policy']}){note}")
    print(f"{'job':<12}{'err mHa':>9}{'<1.6':>6}{'JCT s':>8}{'iters':>6}{'shots':>8}{'core-s':>9}"
          f"{'QPU s':>8}{'prep s':>8}{'peak MB':>9}  stop")
    for r in ev["jobs"]:
        print(f"{r['job_id']:<12}{_f(r['error_mha'], '9.3f')}{_f(r['chem_acc'], '>6')}{_f(r['jct_s'], '8.1f')}"
              f"{r['iterations']:>6}{r['shots']:>8}{r['core_seconds']:>9.1f}{r['qpu_service_s']:>8.1f}"
              f"{r['prep_seconds']:>8.1f}{r['peak_mem_mb']:>9.0f}  {r['stop_reason']}")
    t = ev["totals"]
    print(f"{'TOTAL':<12}{_f(t['mean_error_mha'], '9.3f')}{'':>6}{_f(t['mean_jct_s'], '8.1f')}{'':>6}"
          f"{t['shots']:>8}{t['core_seconds']:>9.1f}{t['qpu_service_s']:>8.1f}{'':>8}{t['peak_mem_mb']:>9.0f}"
          f"  makespan {_f(t['makespan_s'], '.1f')} s  (err/JCT are means)")


if __name__ == "__main__":
    for d in sys.argv[1:]:
        print_table(evaluate(Path(d)))
