"""Batch 3: tune every policy on the TUNING split in replay, freeze the winners, then evaluate ONCE on held-out.

  python scripts/sweep.py --phase tune    --telemetry <live run dirs ...>      # all four grids, writes frozen params
  python scripts/sweep.py --phase heldout --telemetry <live run dirs ...>      # refuses without frozen params
  python scripts/sweep.py --phase report  --heldout-dir results/heldout_<ts>  # rebuild the tables only
  python scripts/sweep.py --phase tune --dry-run --energy synthetic            # mechanics only, never in docs/

Workload: configs/main3.toml (6 cores, 5000 MB, QPU overhead 2 s + 2e-4 s/shot, arrivals 0/5/10 s), with its pools
replaced by the split's tuning (or held-out) geometries in order. Classical times in replay are MODELED; QPU time is
always MODELED; errors are against FCI (recorded energy) or, in a dry run only, a synthetic limit.

SELECTION RULE (fixed before any sweep ran; also written into frozen_params.json and the results doc):
  1. Target: chemical accuracy, 1.6 mHa per job. A grid point QUALIFIES if, in the median over seeds, every tuning
     job ends at or below the target.
  2. Score: median over seeds of (total core-seconds + LAMBDA * total QPU-seconds), LAMBDA = 1.
  3. Winner: the lowest score among qualifying points (ties: lower median mean error, then grid order).
  4. If no point qualifies, the winner is the point with the lowest median mean error, and the record says so.
  Sensitivity: the same rule with LAMBDA = 0 and LAMBDA = 10 is reported, never used for the frozen winners.

Fairness: every baseline gets a grid of comparable size and the same rule. cpu_adaptive copies tuned fixed's shots,
K, b and iterations, and tunes only its own two parameters (it is fixed's ablation).

Guards (CLAUDE.md, batch 3 section 0):
  * --phase heldout refuses to run without the frozen params file, and refuses a second run with the same file
    unless --rerun-reason says why (e.g. a bug fixed after the first run; the reason is recorded).
  * Without --dry-run: energy must be "recorded" (synthetic curves are not results) and the 16-orbital cost model
    data/n2_631g_fc/cost_model.json must exist (the legacy 12-orbital one would mis-model solve times).
  * --dry-run writes everything under results/ (gitignored) and never touches docs/results/.
  * Recorded energy is only defined inside the recorded subspace-dimension range of each pool. A replay that needs
    an energy outside it fails with EnergyCoverageError (qcs.sim.replay, uncovered = "refuse"); the failure is a
    record like any other failed replay (the point cannot qualify) and is counted separately as n_coverage_refused,
    so grid points the telemetry cannot evaluate are visible, never silently scored.
"""
from __future__ import annotations

import argparse
import dataclasses
import itertools
import json
import multiprocessing as mp
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from qcs import DATA, RESULTS, ROOT  # noqa: E402
from qcs.eval.records import finite, make_record, score  # noqa: E402
from qcs.policies import get_policy  # noqa: E402
from qcs.sim.replay import Replay, load_config, run_alone  # noqa: E402

PROBLEM = "n2_631g_fc"
CONFIG = ROOT / "configs" / "main3.toml"
SPLIT = DATA / PROBLEM / "split.json"
COST_MODEL = DATA / PROBLEM / "cost_model.json"  # refit from 16-orbital profile_kp.csv (batch 3, section 3.1)
FROZEN = ROOT / "docs" / "results" / "frozen_params.json"

TARGET_MHA = 1.6
LAMBDA = 1.0
SENSITIVITY_LAMBDAS = (0.0, 10.0)
TUNING_SEEDS = (0, 1, 2, 3, 4)
HELDOUT_SEEDS = tuple(range(100, 110))  # different from tuning, fixed in advance

TUTORIAL_FIXED = dict(initial_shots=20_000, shots_per_iteration=0, samples_per_batch=1000, num_batches=2,
                      threads_per_batch=1, iterations=5)
MAIN_LABELS = ("tutorial_fixed", "tuned_fixed", "cpu_adaptive", "pollux", "goodput")
ABLATION_LABELS = ("goodput_no_novelty", "goodput_no_batch_value", "goodput_no_stop_rule")
SELECTION_RULE = (
    f"Target {TARGET_MHA} mHa per job; a point qualifies if the median over seeds of every tuning job's final error "
    f"is <= target. Score = median over seeds of (total core-s + lambda * total QPU-s), lambda = {LAMBDA}. "
    "Winner = lowest score among qualifying points (ties: lower median mean error, then grid order). "
    "If none qualifies: lowest median mean error, flagged. Sensitivity winners with lambda = 0 and 10 are reported "
    "only.")
ADAPTIVE = {"goodput", "cpu_adaptive", "pollux"}  # policies that take a cost_model parameter


# ---- grids ---------------------------------------------------------------------------------------------------------

def product(**axes) -> list[dict]:
    keys = list(axes)
    return [dict(zip(keys, vals)) for vals in itertools.product(*(axes[k] for k in keys))]


def grid(policy: str, tuned_fixed: dict | None = None) -> list[dict]:
    if policy == "fixed":
        return product(initial_shots=[10_000, 20_000, 40_000], shots_per_iteration=[0, 10_000],
                       samples_per_batch=[250, 500, 1000, 2000], num_batches=[1, 2, 4], threads_per_batch=[1, 2],
                       iterations=[3, 5, 8])
    if policy == "goodput":
        return product(initial_shots=[10_000, 20_000], shot_growth=[0.25, 0.5, 1.0], min_new_strings=[5, 10, 20],
                       tau_missing_mass=[0.001, 0.002, 0.004], eps_mha=[0.3, 0.5],
                       min_marginal_frac=[0.3, 0.5, 0.7], samples_per_batch=[500, 1000])
    if policy == "pollux":
        return product(initial_shots=[10_000, 20_000], shot_growth=[0.5, 1.0], min_efficiency=[0.001, 0.004],
                       samples_per_batch=[500, 1000], num_batches=[1, 2, 4], iterations=[3, 5, 8],
                       min_marginal_frac=[0.3, 0.7], rho=[-1.0, 0.0])
    if policy == "cpu_adaptive":
        if tuned_fixed is None:
            raise ValueError("cpu_adaptive's grid is built on tuned fixed's winner: tune fixed first")
        same = {k: tuned_fixed[k] for k in ("initial_shots", "shots_per_iteration", "samples_per_batch",
                                            "num_batches", "iterations")}
        return [{**same, **p} for p in product(min_marginal_frac=[0.3, 0.5, 0.7], max_threads=[2, 4, 6])]
    raise ValueError(f"no grid for {policy!r}")


# ---- one replay --------------------------------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class Settings:
    split_key: str  # "tuning" or "held_out"
    energy: str
    telemetry: tuple[str, ...]
    cost_model: str | None


@dataclasses.dataclass(frozen=True)
class Task:
    phase: str
    label: str
    policy: str
    params: dict
    point: int
    seed: int
    settings: Settings
    out_dir: str | None = None  # keep a run dir (winners and held-out runs only)
    alone: bool = False  # also replay each job alone, for slowdown


def workload(st: Settings, seed: int):
    cfg, jobs, _ = load_config(CONFIG)
    pools = json.loads(SPLIT.read_text())[st.split_key]
    if len(pools) != len(jobs):
        raise ValueError(f"{CONFIG.name} has {len(jobs)} jobs but the {st.split_key} split has {len(pools)} pools")
    jobs = [dataclasses.replace(j, job_id=p, pool=p, problem=PROBLEM) for j, p in zip(jobs, pools)]
    cfg.energy, cfg.telemetry, cfg.cost_model, cfg.seed = st.energy, list(st.telemetry), st.cost_model, seed
    return cfg, jobs


def policy_params(policy: str, params: dict, st: Settings) -> dict:
    return {**params, "cost_model": st.cost_model} if policy in ADAPTIVE and st.cost_model else dict(params)


def run_task(t: Task) -> dict:
    meta = dict(phase=t.phase, label=t.label, policy=t.policy, params=t.params, point=t.point, seed=t.seed)
    try:
        cfg, jobs = workload(t.settings, t.seed)
        make = lambda: get_policy(t.policy, **policy_params(t.policy, t.params, t.settings))  # noqa: E731
        out = Path(t.out_dir) if t.out_dir else None
        rep = Replay(cfg, jobs, make(), out)
        summary = rep.run()
        rec = make_record(summary, rep.telemetry(), **meta)
        if out:
            (out / "config.json").write_text(json.dumps(dict(
                label=t.label, policy=t.policy, policy_params=t.params, phase=t.phase, seed=t.seed,
                settings=dataclasses.asdict(t.settings), replay=dataclasses.asdict(cfg)), indent=1, default=str))
        if t.alone:
            alone = run_alone(cfg, jobs, make)
            rec["alone_jct_s"] = alone
            for jid, j in rec["jobs"].items():
                j["slowdown"] = None if not alone.get(jid) or j["jct_s"] is None else j["jct_s"] / alone[jid]
            if out:
                (out / "alone.json").write_text(json.dumps(dict(alone_jct_s=alone), indent=1))
        return rec
    except Exception as e:  # a failed replay is a result to report, not a reason to lose the sweep
        return dict(**meta, error=f"{type(e).__name__}: {e}")


def run_tasks(tasks: list[Task], out_jsonl: Path, workers: int) -> list[dict]:
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    recs = []
    t0 = time.time()
    with open(out_jsonl, "a") as fh:
        if workers <= 1:
            it = map(run_task, tasks)
            pool = None
        else:
            pool = mp.get_context("fork").Pool(workers)
            it = pool.imap_unordered(run_task, tasks, chunksize=4)
        try:
            for i, r in enumerate(it, 1):
                fh.write(json.dumps(r, default=float) + "\n")
                recs.append(r)
                if i % 200 == 0 or i == len(tasks):
                    print(f"  {i}/{len(tasks)} replays, {time.time() - t0:.0f} s", flush=True)
        finally:
            if pool:
                pool.close()
                pool.join()
    return recs


# ---- the selection rule --------------------------------------------------------------------------------------------

def _key(params: dict) -> str:
    return json.dumps(params, sort_keys=True)


def point_stats(recs: list[dict], lam: float = LAMBDA, target: float = TARGET_MHA) -> dict:
    """Medians over the seeds of one grid point. A failed replay counts as missing every target (+inf)."""
    ok = [r for r in recs if "error" not in r]
    jobs = sorted({j for r in ok for j in r["jobs"]})
    med_err = {j: statistics.median([finite(r["jobs"][j]["final_error_mha"]) if "error" not in r else float("inf")
                                     for r in recs]) for j in jobs}
    mean_err = [statistics.fmean(finite(x["final_error_mha"]) for x in r["jobs"].values()) if "error" not in r
                else float("inf") for r in recs]
    scores = [score(r, lam) if "error" not in r else float("inf") for r in recs]
    return dict(params=recs[0]["params"], seeds=sorted(r["seed"] for r in recs), n_failed=len(recs) - len(ok),
                n_coverage_refused=sum(is_coverage_refusal(r) for r in recs),
                median_error_mha=med_err, median_mean_error_mha=statistics.median(mean_err),
                median_score=statistics.median(scores),
                qualifies=bool(jobs) and len(ok) == len(recs) and all(e <= target for e in med_err.values()))


def is_coverage_refusal(rec: dict) -> bool:
    """A replay refused because it left the recorded telemetry's subspace range (qcs.sim.energy)."""
    return rec.get("error", "").startswith("EnergyCoverageError")


def select(records: list[dict], lam: float = LAMBDA, target: float = TARGET_MHA) -> dict:
    """Apply the pre-declared selection rule to the records of ONE policy's grid (all seeds)."""
    groups: dict[str, list[dict]] = defaultdict(list)
    order: dict[str, int] = {}
    for r in records:
        k = _key(r["params"])
        groups[k].append(r)
        order.setdefault(k, r.get("point", len(order)))
    stats = [point_stats(g, lam, target) for g in groups.values()]
    keys = list(groups)
    qual = [i for i, s in enumerate(stats) if s["qualifies"]]
    if qual:
        i = min(qual, key=lambda i: (stats[i]["median_score"], stats[i]["median_mean_error_mha"], order[keys[i]]))
        rule = "lowest score among qualifying points"
    else:
        i = min(range(len(stats)), key=lambda i: (stats[i]["median_mean_error_mha"], stats[i]["median_score"],
                                                  order[keys[i]]))
        rule = "NO POINT QUALIFIED: lowest median mean error"
    return dict(params=stats[i]["params"], rule=rule, lam=lam, target_mha=target, n_points=len(stats),
                n_qualifying=len(qual), median_score=stats[i]["median_score"],
                median_error_mha=stats[i]["median_error_mha"],
                median_mean_error_mha=stats[i]["median_mean_error_mha"],
                n_failed_points=sum(s["n_failed"] > 0 for s in stats),
                n_coverage_refused_points=sum(s["n_coverage_refused"] > 0 for s in stats))


# ---- phases --------------------------------------------------------------------------------------------------------

def git_commit() -> dict:
    def g(*a):
        try:
            return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        except Exception:
            return None
    return dict(commit=g("rev-parse", "HEAD"), dirty=bool(g("status", "--porcelain", "--", "qcs", "scripts")))


def check_inputs(args) -> Settings:
    cm = args.cost_model or (str(COST_MODEL) if COST_MODEL.exists() else None)
    if not args.dry_run:
        if args.energy != "recorded":
            sys.exit("refusing: synthetic energy curves are not results (use --dry-run to test mechanics)")
        if not cm or not Path(cm).exists():
            sys.exit(f"refusing: {COST_MODEL} is missing. Refit it from Dev A's 16-orbital profile_kp.csv "
                     "(scripts/fit_models.py, batch 3 section 3.1) or pass --cost-model; --dry-run to test")
        if not args.telemetry:
            sys.exit("refusing: recorded energy needs --telemetry (Dev A's 16-orbital live run dirs)")
    split_key = "tuning" if args.phase == "tune" else "held_out"
    return Settings(split_key, args.energy, tuple(args.telemetry or ()), cm)


def telemetry_coverage(st: Settings) -> None:
    """Print the recorded d range per pool. Replay refuses any batch outside it (EnergyCoverageError): below the
    range the flat-held curve would be optimistic, above it pessimistic."""
    if st.energy != "recorded":
        return
    from qcs.sim.energy import load_iterations

    dims = defaultdict(list)
    for it in load_iterations(st.telemetry):
        dims[it["pool"]] += it["batch_dims"]
    pools = json.loads(SPLIT.read_text())[st.split_key]
    for p in pools:
        d = dims.get(p)
        print(f"  telemetry {p}: " + (f"d in [{min(d)}, {max(d)}], {len(d)} batches" if d else "NONE"))
    missing = [p for p in pools if p not in dims]
    if missing:
        sys.exit(f"refusing: no recorded telemetry for {missing}; replay would have no energy curve for them")


def tasks_for(phase, label, policy, points, seeds, st, run_dir=None, alone=False) -> list[Task]:
    return [Task(phase, label, policy, p, i, s, st,
                 str(run_dir / f"{label}_s{s}") if run_dir else None, alone)
            for i, p in enumerate(points) for s in seeds]


def phase_tune(args, st: Settings) -> None:
    ts = time.strftime("%Y%m%d-%H%M%S")
    out = Path(args.out or RESULTS / f"sweep_{ts}{'_DRYRUN' if args.dry_run else ''}")
    seeds = tuple(args.seeds or TUNING_SEEDS)
    sizes, winners, sens, recs_by = {}, {}, {lam: {} for lam in SENSITIVITY_LAMBDAS}, {}
    order = [p for p in ("fixed", "cpu_adaptive", "goodput", "pollux") if p in args.policies]
    for pol in order:
        pts = grid(pol, winners.get("tuned_fixed", {}).get("params")) if args.grid is None else args.grid[pol]
        sizes[pol] = len(pts)
        print(f"{pol}: grid of {len(pts)} points x {len(seeds)} seeds = {len(pts) * len(seeds)} replays")
        recs = run_tasks(tasks_for("tune", pol, pol, pts, seeds, st), out / "runs.jsonl", args.workers)
        recs_by[pol] = recs
        label = "tuned_fixed" if pol == "fixed" else pol
        winners[label] = dict(policy=pol, **select(recs, LAMBDA))
        for lam in SENSITIVITY_LAMBDAS:
            s = select(recs, lam)
            sens[lam][label] = dict(params=s["params"], rule=s["rule"], median_score=s["median_score"])
        w = winners[label]
        print(f"  winner ({w['rule']}, {w['n_qualifying']}/{w['n_points']} qualify): {w['params']}  "
              f"score {w['median_score']:.1f}")
        if any("error" in r for r in recs):
            print(f"  WARNING: {sum('error' in r for r in recs)} replays failed; see {out / 'runs.jsonl'}")
        if w["n_coverage_refused_points"]:
            print(f"  COVERAGE: {w['n_coverage_refused_points']}/{w['n_points']} grid points left the recorded "
                  "telemetry range on at least one seed and were refused (not scored)")
    if "fixed" in order:
        winners["tutorial_fixed"] = dict(policy="fixed", params=TUTORIAL_FIXED, rule="not tuned (tutorial default)")
        tut = [r for r in recs_by["fixed"] if _key(r["params"]) == _key(TUTORIAL_FIXED)]
        if tut:
            winners["tutorial_fixed"].update({k: v for k, v in point_stats(tut).items() if k != "params"})
    # winners' run dirs (seed = first tuning seed), for inspection; the sweep itself keeps records only
    keep = [Task("tune", label, w["policy"], w["params"], 0, seeds[0], st, str(out / "winners" / label))
            for label, w in winners.items()]
    run_tasks(keep, out / "winners.jsonl", 1)
    frozen = dict(
        created=time.strftime("%Y-%m-%d %H:%M:%S"), sweep_timestamp=ts, sweep_dir=str(out), **git_commit(),
        dry_run=args.dry_run, problem=PROBLEM, workload=str(CONFIG.relative_to(ROOT)),
        tuning_split=json.loads(SPLIT.read_text())["tuning"], energy=st.energy, telemetry=list(st.telemetry),
        cost_model=st.cost_model, tuning_seeds=list(seeds), heldout_seeds=list(HELDOUT_SEEDS), target_mha=TARGET_MHA,
        lam=LAMBDA, sensitivity_lambdas=list(SENSITIVITY_LAMBDAS), selection_rule=SELECTION_RULE, grid_sizes=sizes,
        policies=winners, sensitivity={str(k): v for k, v in sens.items()}, heldout_runs=[])
    path = frozen_path(args)
    if path.exists() and not args.dry_run and not args.overwrite_frozen:
        sys.exit(f"refusing to overwrite {path} (it may already have a held-out run); pass --overwrite-frozen")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(frozen, indent=1, default=float))
    print(f"\nfrozen parameters written to {path}\nsweep records in {out / 'runs.jsonl'}")


def frozen_path(args) -> Path:
    if args.frozen:
        return Path(args.frozen)
    if args.dry_run:
        return Path(args.out or RESULTS / "sweep_DRYRUN") / "frozen_params.json"
    return FROZEN


def heldout_policies(frozen: dict) -> dict[str, tuple[str, dict]]:
    pols = {label: (w["policy"], w["params"]) for label, w in frozen["policies"].items() if label in MAIN_LABELS}
    if "goodput" in pols:
        g = pols["goodput"][1]
        tf = frozen["policies"].get("tuned_fixed", {}).get("params", TUTORIAL_FIXED)
        pols["goodput_no_novelty"] = ("goodput", {**g, "use_novelty": False,
                                                  "shots_per_iteration": tf["shots_per_iteration"]})
        pols["goodput_no_batch_value"] = ("goodput", {**g, "use_batch_value": False})
        pols["goodput_no_stop_rule"] = ("goodput", {**g, "use_stop_rule": False, "max_iterations": tf["iterations"]})
    return pols


def phase_heldout(args, st: Settings) -> None:
    path = frozen_path(args)
    if not path.exists():
        sys.exit(f"refusing: {path} does not exist. Run --phase tune first: parameters must be frozen before "
                 "held-out jobs are run")
    frozen = json.loads(path.read_text())
    if frozen.get("dry_run") and not args.dry_run:
        sys.exit(f"refusing: {path} comes from a dry run (synthetic energies)")
    if frozen.get("heldout_runs") and not args.rerun_reason:
        sys.exit(f"refusing: held-out was already run with {path} ({frozen['heldout_runs'][-1]['dir']}). It runs "
                 "ONCE. After a bug fix, re-run everything (tuning included) or pass --rerun-reason and report both")
    if (st.energy, st.cost_model) != (frozen["energy"], frozen["cost_model"]):
        sys.exit("refusing: energy source / cost model differ from the ones the parameters were tuned with")
    ts = time.strftime("%Y%m%d-%H%M%S")
    out = Path(args.out or RESULTS / f"heldout_{ts}{'_DRYRUN' if args.dry_run else ''}")
    seeds = tuple(args.seeds or frozen["heldout_seeds"])
    tasks = []
    for label, (pol, params) in heldout_policies(frozen).items():
        tasks += tasks_for("heldout", label, pol, [params], seeds, st, out / "runs", alone=True)
    print(f"held-out: {len(tasks)} replays ({len(tasks) // len(seeds)} policies x {len(seeds)} seeds)")
    run_tasks(tasks, out / "runs.jsonl", args.workers)
    if not args.skip_oracle:
        pts = grid("fixed") if args.grid is None else args.grid["fixed"]
        print(f"oracle: fixed grid of {len(pts)} points on held-out x {len(seeds)} seeds (evaluation only)")
        run_tasks(tasks_for("oracle", "fixed_grid", "fixed", pts, seeds, st), out / "oracle.jsonl", args.workers)
    frozen.setdefault("heldout_runs", []).append(dict(dir=str(out), at=ts, seeds=list(seeds), **git_commit(),
                                                      rerun_reason=args.rerun_reason))
    path.write_text(json.dumps(frozen, indent=1, default=float))
    write_report(out, frozen, args)


def write_report(out: Path, frozen: dict, args) -> None:
    from qcs.eval.report import heldout_report

    recs = [json.loads(x) for x in (out / "runs.jsonl").read_text().splitlines() if x.strip()]
    orc_f = out / "oracle.jsonl"
    orc = [json.loads(x) for x in orc_f.read_text().splitlines() if x.strip()] if orc_f.exists() else []
    md = heldout_report(recs, orc, frozen)
    (out / "tables.md").write_text(md)
    print(f"\ntables written to {out / 'tables.md'}")
    if not args.dry_run and not frozen.get("dry_run"):
        dst = ROOT / "docs" / "results" / "replay_comparison.tables.md"
        dst.write_text(md)
        print(f"and copied to {dst} (paste into docs/results/replay_comparison.md, keep the prose sections)")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--phase", choices=["tune", "heldout", "report"], required=True)
    ap.add_argument("--energy", choices=["recorded", "synthetic"], default="recorded")
    ap.add_argument("--telemetry", nargs="+", help="16-orbital live run dirs or telemetry.jsonl files")
    ap.add_argument("--cost-model", help=f"default {COST_MODEL.relative_to(ROOT)}")
    ap.add_argument("--policies", nargs="+", default=["fixed", "cpu_adaptive", "goodput", "pollux"])
    ap.add_argument("--seeds", nargs="+", type=int, help="override the declared seed list (tests only)")
    ap.add_argument("--workers", type=int, default=max(1, (mp.cpu_count() or 2) - 1))
    ap.add_argument("--out", help="output dir (default results/sweep_<ts> or results/heldout_<ts>)")
    ap.add_argument("--frozen", help=f"frozen params file (default {FROZEN.relative_to(ROOT)})")
    ap.add_argument("--heldout-dir", help="--phase report: the held-out output dir to rebuild tables from")
    ap.add_argument("--skip-oracle", action="store_true")
    ap.add_argument("--rerun-reason", help="allow a second held-out run with the same frozen params; recorded")
    ap.add_argument("--overwrite-frozen", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="mechanics only: allows synthetic energy, writes to results/")
    args = ap.parse_args(argv)
    args.grid = None
    run(args)


def run(args) -> None:
    """Entry point shared by main() and the tests (tests set args.grid to tiny grids: {policy: [params, ...]})."""
    if args.phase == "report":
        out = Path(args.heldout_dir)
        write_report(out, json.loads(frozen_path(args).read_text()), args)
        return
    st = check_inputs(args)
    telemetry_coverage(st)
    (phase_tune if args.phase == "tune" else phase_heldout)(args, st)


if __name__ == "__main__":
    main()
