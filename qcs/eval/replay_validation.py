"""Replay vs live, leave-one-run-out (batch 3, section 3.2). Evaluation side: errors use FCI references.

For each live run: replay the SAME policy, settings, jobs and arrivals in recorded mode, with telemetry from every
OTHER run of the same pools (a run is never replayed from its own energies), over several replay seeds. Compare per
job: iterations, shots, final error vs FCI (mHa), JCT, core-seconds; and per iteration, the mean CI strings per batch
(live `batch_strings` vs qcs.sim.pool.SubspaceProxy's).

    python -m qcs.eval.replay_validation data/n2_631g_fc/telemetry/grid_v1/runs/* \
        --out docs/results/replay_validation.md [--seeds 0 1 2 3 4] [--cost-model ...]

Live classical times are MEASURED; replay classical times are MODELED; QPU time is MODELED in both.

Coverage: replays here run with uncovered = "flag" (qcs.sim.replay), so a batch whose subspace dimension falls
outside the recorded range of the OTHER runs is still replayed, but counted: such a batch's energy is the flat-held
curve end (below the range: optimistic; above: pessimistic), not an estimate. Its row is marked and the counts are in
the summary; read every comparison that includes such batches as contaminated by that hold.

Limitation (state it with any number from here): leave-one-run-out removes only the run itself. The pool's energy
curve is still fitted on its sibling runs (same pool, same shot prefix, same job seed, neighbouring settings), so this
is close to an in-sample check. docs/replay_calibration_plan.md asks for calibrate/validate folds by b instead
(F1: calibrate on b = 500 and 2000, validate on b = 1000; F2: the reverse, an extrapolation test), which this module
does not implement yet.
"""
from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

from qcs.eval.metrics import evaluate, evaluate_summary
from qcs.policies import get_policy
from qcs.quantum import QPUConfig
from qcs.sim.replay import Replay, ReplayConfig, ReplayJob


def _cfg(run: Path) -> dict:
    return json.loads((run / "config.json").read_text())


def _pools(run: Path) -> set[str]:
    return {j["pool"] for j in json.loads((run / "summary.json").read_text())["jobs"]}


def _iterations(lines) -> dict[tuple[str, int], dict]:
    return {(x["job_id"], x["iteration"]): x for x in lines if x["type"] == "iteration"}


def validate_run(run: Path, others: list[Path], seeds, cost_model: str | None) -> dict:
    cfg = _cfg(run)
    live_sum = json.loads((run / "summary.json").read_text())
    live_ev = {r["job_id"]: r for r in evaluate(run)["jobs"]}
    live_it = _iterations(json.loads(x) for x in (run / "telemetry.jsonl").read_text().splitlines() if x.strip())
    pol = dict(cfg["policy"])
    name = pol.pop("name")
    seed = cfg.get("run", {}).get("seed", 0)
    jobs = [ReplayJob(j["job_id"], j["problem"], j["pool"], j["arrival_s"], seed=seed) for j in live_sum["jobs"]]
    rt = cfg.get("runtime", {})
    out = dict(run=run.name, n_telemetry_runs=len(others), jobs={})
    per_seed = []
    for s in seeds:
        rc = ReplayConfig(total_cores=rt.get("total_cores", 4), mem_budget_mb=rt.get("mem_budget_mb", 5000),
                          qpu=QPUConfig(**cfg.get("qpu", {})), max_wall_s=rt.get("max_wall_s", 3600) * 10, seed=s,
                          energy="recorded", telemetry=[str(o) for o in others], cost_model=cost_model,
                          uncovered="flag")
        rep = Replay(rc, jobs, get_policy(name, **pol))
        summ = rep.run()
        ev = {r["job_id"]: r for r in evaluate_summary(summ)["jobs"]}
        cov = {r["job_id"]: (r.get("batches_below_coverage", 0), r.get("batches_above_coverage", 0))
               for r in summ["jobs"]}
        for jid, (lo, hi) in cov.items():
            ev[jid] = {**ev[jid], "below": lo, "above": hi}
        its = _iterations(rep.telemetry())
        per_seed.append((ev, its))
    for jid, lv in live_ev.items():
        reps = [ev[jid] for ev, _ in per_seed]
        strings = []
        for (j, t), x in sorted(live_it.items()):
            if j != jid:
                continue
            r = [its[(j, t)] for _, its in per_seed if (j, t) in its]
            if r:
                strings.append((t, statistics.fmean(x["batch_strings"]),
                                statistics.median(statistics.fmean(y["batch_strings"]) for y in r)))
        out["jobs"][jid] = dict(
            live=dict(iterations=lv["iterations"], shots=lv["shots"], error_mha=lv["error_mha"], jct_s=lv["jct_s"],
                      core_s=lv["core_seconds"]),
            replay=dict(iterations=statistics.median(r["iterations"] for r in reps),
                        shots=statistics.median(r["shots"] for r in reps),
                        error_mha=statistics.median(r["error_mha"] for r in reps),
                        jct_s=statistics.median(r["jct_s"] for r in reps),
                        core_s=statistics.median(r["core_seconds"] for r in reps),
                        batches_below_coverage=sum(r["below"] for r in reps),
                        batches_above_coverage=sum(r["above"] for r in reps)),
            strings=strings)
    return out


def validate(runs: list[Path], seeds=(0, 1, 2, 3, 4), cost_model: str | None = None) -> list[dict]:
    res = []
    for run in runs:
        others = [o for o in runs if o != run and _pools(o) & _pools(run)]
        res.append(validate_run(run, others, seeds, cost_model))
    return res


def to_markdown(res: list[dict], seeds, cost_model: str | None) -> str:
    L = ["| run | job | iters live/replay | shots live/replay | error mHa live | error mHa replay | "
         "JCT s live | JCT s replay | core-s live | core-s replay | strings it0 live/replay | "
         "strings last it live/replay | replay batches below/above recorded d range (all seeds) |",
         "|---" * 13 + "|"]
    d_err, r_jct, r_core, r_str0, r_strl = [], [], [], [], []
    n_rows = n_flagged = 0
    for r in res:
        for jid, j in r["jobs"].items():
            lv, rp, st = j["live"], j["replay"], j["strings"]
            d_err.append(rp["error_mha"] - lv["error_mha"])
            r_jct.append(rp["jct_s"] / lv["jct_s"])
            r_core.append(rp["core_s"] / lv["core_s"])
            if st:
                r_str0.append(st[0][2] / st[0][1])
                r_strl.append(st[-1][2] / st[-1][1])
            s0 = f"{st[0][1]:.0f}/{st[0][2]:.0f}" if st else "-"
            sl = f"{st[-1][1]:.0f}/{st[-1][2]:.0f}" if st else "-"
            lo, hi = rp.get("batches_below_coverage", 0), rp.get("batches_above_coverage", 0)
            n_rows += 1
            n_flagged += bool(lo or hi)
            cv = f"**{lo}/{hi}**" if lo or hi else "0/0"
            L.append(f"| {r['run']} | {jid} | {lv['iterations']}/{rp['iterations']:g} | {lv['shots']}/{rp['shots']:g} "
                     f"| {lv['error_mha']:.2f} | {rp['error_mha']:.2f} | {lv['jct_s']:.1f} | {rp['jct_s']:.1f} "
                     f"| {lv['core_s']:.1f} | {rp['core_s']:.1f} | {s0} | {sl} | {cv} |")

    def q(xs, fmt):
        xs = sorted(xs)
        return (f"median {statistics.median(xs):{fmt}}, range [{xs[0]:{fmt}}, {xs[-1]:{fmt}}]") if xs else "-"
    head = [
        f"Replay settings: recorded energy, leave-one-run-out, replay seeds {list(seeds)} (median over seeds), "
        f"cost model {cost_model or 'data/cost_model.json (LEGACY 12-orbital: alpha, s)'}; each pool's solve-time "
        "scale, per-batch overhead and prep time come from the other runs' telemetry.",
        "Live classical times MEASURED; replay classical times MODELED; QPU MODELED in both; errors vs FCI.\n",
        "| comparison | replay vs live |", "|---|---|",
        f"| final error, replay - live (mHa) | {q(d_err, '+.2f')} |",
        f"| JCT, replay / live | {q(r_jct, '.2f')} |",
        f"| core-seconds, replay / live | {q(r_core, '.2f')} |",
        f"| strings per batch, iteration 0, replay / live | {q(r_str0, '.2f')} |",
        f"| strings per batch, last iteration, replay / live | {q(r_strl, '.2f')} |",
        f"| job rows with replay batches outside the recorded d range | {n_flagged} of {n_rows} |", "",
        "Validation method: leave-one-run-out (near in-sample: sibling runs of the same pool stay in the curve). "
        "Not the b-fold design of docs/replay_calibration_plan.md.\n"]
    return "\n".join(head + L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--seeds", nargs="+", type=int, default=[0, 1, 2, 3, 4])
    ap.add_argument("--cost-model")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--json", type=Path, help="also write the raw comparison as JSON")
    args = ap.parse_args()
    runs = sorted(r for r in args.runs if (r / "summary.json").exists())
    res = validate(runs, args.seeds, args.cost_model)
    md = to_markdown(res, args.seeds, args.cost_model)
    if args.json:
        args.json.write_text(json.dumps(res, indent=1))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(md)
    print(md)


if __name__ == "__main__":
    main()
