"""Error-vs-cost grid: run single SQD jobs with fixed settings, one after another, and keep full telemetry.

  python scripts/error_cost_grid.py configs/grid_error_cost.toml --dry-run   # list planned runs
  python scripts/error_cost_grid.py configs/grid_error_cost.toml             # run (resumes; skips finished runs)
  python scripts/error_cost_grid.py configs/grid_error_cost.toml --status    # progress from the index

Output: data/<problem>/telemetry/<name>/
  manifest.json            grid spec, git commit, package versions, host (rewritten at each launch; old ones kept
                           as manifest.<timestamp>.json)
  index.jsonl              one line per attempted run: status (ok | timeout | failed), wall time, seed, settings
  runs/<run_id>/           config.json (exact settings + seed + git commit), telemetry.jsonl, summary.json
  failed/<run_id>.<ts>/    partial output and error.txt of a failed run
A run is written to runs/.tmp_<run_id>/ and renamed to runs/<run_id>/ only after it ends, so a finished run is
never overwritten and an interrupted one is never mistaken for finished.

No reference energies are read here (CLAUDE.md rule); errors are computed later in qcs/eval.
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import tomllib
import traceback
from importlib import metadata
from pathlib import Path

from qcs import DATA, ROOT
from qcs.policies.fixed import FixedPolicy
from qcs.quantum import QPUConfig
from qcs.runtime import JobSpec, Runtime, RuntimeConfig


def run_id(geom, shots, b, k, p, seed):
    return f"{geom}_s{shots}_b{b}_K{k}_p{p}_seed{seed}"


def plan(spec):
    p = spec["threads_per_batch"]
    runs = [dict(geometry=g, shots=s, samples_per_batch=b, num_batches=k, threads_per_batch=p, seed=seed)
            for g, s, b, k, seed in itertools.product(spec["geometries"], spec["shots"], spec["samples_per_batch"],
                                                       spec["num_batches"], spec["seeds"])]
    # cheapest first (solve time grows with b, then shots); geometries interleaved so a partial grid covers all
    runs.sort(key=lambda r: (r["samples_per_batch"], r["shots"], r["num_batches"], r["seed"], r["geometry"]))
    for r in runs:
        r["run_id"] = run_id(r["geometry"], r["shots"], r["samples_per_batch"], r["num_batches"], p, r["seed"])
    return runs


def git_info():
    def git(*a):
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return dict(commit=git("rev-parse", "HEAD"), branch=git("rev-parse", "--abbrev-ref", "HEAD"),
                dirty=bool(git("status", "--porcelain", "--untracked-files=no")))


def meminfo_mb(key="MemAvailable"):
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith(key + ":"):
            return int(line.split()[1]) / 1024
    return float("nan")


def resources():
    return dict(mem_available_mb=round(meminfo_mb(), 1), mem_total_mb=round(meminfo_mb("MemTotal"), 1),
                load1=os.getloadavg()[0], logical_cpus=os.cpu_count())


def resources_ok(pre, physical):
    r = resources()
    problems = []
    if r["mem_available_mb"] < pre["min_mem_available_mb"]:
        problems.append(f"MemAvailable {r['mem_available_mb']:.0f} MB < {pre['min_mem_available_mb']}")
    if r["load1"] / r["logical_cpus"] > pre["max_load_per_core"]:
        problems.append(f"load {r['load1']:.2f} on {r['logical_cpus']} CPUs > {pre['max_load_per_core']}/CPU")
    if physical < pre["cores_needed"] + 1:
        problems.append(f"{physical} physical cores < {pre['cores_needed']} + 1 (core 0 kept for the runtime)")
    return r, problems


def wait_for_resources(pre, physical, max_wait_s=600):
    t0 = time.time()
    while True:
        r, problems = resources_ok(pre, physical)
        if not problems:
            return r
        if time.time() - t0 > max_wait_s:
            raise SystemExit(f"resources not available after {max_wait_s}s: {'; '.join(problems)}")
        print(f"  waiting for resources: {'; '.join(problems)}", flush=True)
        time.sleep(30)


def versions():
    out = {"python": sys.version.split()[0]}
    for pkg in ("qiskit-addon-sqd", "ffsim", "pyscf", "numpy", "scipy"):
        try:
            out[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            out[pkg] = None
    return out


def read_index(path):
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def status(out_dir, runs):
    idx = read_index(out_dir / "index.jsonl")
    done = {r["run_id"] for r in runs if (out_dir / "runs" / r["run_id"] / "summary.json").exists()}
    by = {}
    for e in idx:
        by[e["status"]] = by.get(e["status"], 0) + 1
    walls = [e["wall_s"] for e in idx if e["status"] in ("ok", "timeout")]
    print(f"{len(done)}/{len(runs)} runs finished; index: {by}")
    if walls:
        print(f"wall per finished run: mean {sum(walls) / len(walls):.0f}s, last {walls[-1]:.0f}s, "
              f"total {sum(walls) / 3600:.2f} h")
    nxt = [r["run_id"] for r in runs if r["run_id"] not in done][:3]
    if nxt:
        print("next:", ", ".join(nxt))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--limit", type=int, help="run at most this many new runs")
    ap.add_argument("--only", nargs="*", help="only these geometries")
    args = ap.parse_args()

    spec_path = Path(args.spec)
    spec = tomllib.loads(spec_path.read_text())
    problem = spec["problem"]
    split = json.loads((DATA / problem / "split.json").read_text())
    bad = sorted(set(spec["geometries"]) & set(split["held_out"]))
    if bad:
        raise SystemExit(f"refusing held-out geometries {bad} (never tune on held_out; see CLAUDE.md)")
    p = spec["threads_per_batch"]
    cores_needed = max(spec["num_batches"]) * p
    if spec["runtime"]["total_cores"] < cores_needed:
        raise SystemExit(f"runtime.total_cores {spec['runtime']['total_cores']} < {cores_needed} needed")

    runs = plan(spec)
    if args.only:
        runs = [r for r in runs if r["geometry"] in args.only]
    out_dir = DATA / problem / "telemetry" / spec["name"]
    if args.status:
        return status(out_dir, runs)
    done = {r["run_id"] for r in runs if (out_dir / "runs" / r["run_id"] / "summary.json").exists()}
    todo = [r for r in runs if r["run_id"] not in done]
    if args.limit is not None:
        todo = todo[: args.limit]
    print(f"grid {spec['name']}: {len(runs)} runs, {len(done)} already finished, {len(todo)} to run")
    if args.dry_run:
        for r in todo:
            print("  ", r["run_id"])
        return

    from qcs.executor import physical_cores
    physical = len(physical_cores())
    pre = dict(spec.get("preflight", {}), cores_needed=cores_needed)
    pre.setdefault("min_mem_available_mb", 2500)
    pre.setdefault("max_load_per_core", 0.5)
    r0, problems = resources_ok(pre, physical)
    print(f"preflight: {r0}, physical cores {physical}, need {cores_needed} (+1 for runtime)")
    if problems:
        raise SystemExit("preflight failed: " + "; ".join(problems))

    (out_dir / "runs").mkdir(parents=True, exist_ok=True)
    for tmp in (out_dir / "runs").glob(".tmp_*"):  # leftovers of an interrupted run: discard, will be redone
        print(f"removing interrupted partial run {tmp.name}")
        shutil.rmtree(tmp)
    git = git_info()
    if git["dirty"]:
        print("WARNING: tracked files have uncommitted changes; the recorded commit does not fully describe the code")
    manifest = dict(name=spec["name"], spec=spec, spec_file=str(spec_path), git=git, versions=versions(),
                    host=dict(node=platform.node(), platform=platform.platform(), physical_cores=physical, **r0),
                    launched=time.strftime("%Y-%m-%dT%H:%M:%S%z"), pid=os.getpid(), n_runs=len(runs),
                    run_order=[r["run_id"] for r in runs],
                    notes="single job per run; quantum time MODELED (qpu), classical time MEASURED (wall clock)")
    mpath = out_dir / "manifest.json"
    if mpath.exists():
        mpath.rename(out_dir / f"manifest.{time.strftime('%Y%m%d-%H%M%S')}.json")
    mpath.write_text(json.dumps(manifest, indent=1))

    t_grid = time.time()
    for i, r in enumerate(todo, 1):
        res = wait_for_resources(pre, physical)
        rid = r["run_id"]
        print(f"\n=== [{i}/{len(todo)}] {rid}  (mem avail {res['mem_available_mb']:.0f} MB, load {res['load1']:.2f})",
              flush=True)
        policy = FixedPolicy(initial_shots=r["shots"], shots_per_iteration=0, samples_per_batch=r["samples_per_batch"],
                             num_batches=r["num_batches"], threads_per_batch=p, iterations=spec["iterations"])
        rcfg = RuntimeConfig(qpu=QPUConfig(**spec.get("qpu", {})), max_wall_s=spec["max_wall_s_per_run"],
                             max_iterations_per_job=spec["iterations"], **spec["runtime"])
        job = JobSpec(job_id=r["geometry"], problem=problem, pool=r["geometry"], arrival_s=0.0, seed=r["seed"])
        tmp = out_dir / "runs" / f".tmp_{rid}"
        tmp.mkdir()
        (tmp / "config.json").write_text(json.dumps(dict(
            run=r, grid=spec["name"], problem=problem, iterations=spec["iterations"],
            policy=dict(name="fixed", **{k: v for k, v in vars(policy).items() if k != "name"}),
            runtime=dict(spec["runtime"], max_wall_s=spec["max_wall_s_per_run"]), qpu=spec.get("qpu", {}),
            git=git, resources_before=res), indent=1))
        t0 = time.time()
        entry = dict(run_id=rid, **{k: v for k, v in r.items() if k != "run_id"}, started=time.strftime("%H:%M:%S"))
        try:
            summary = Runtime(rcfg, [job], policy, tmp, verbose=True).run()
            js = summary["jobs"][0]
            entry.update(status="timeout" if js["stop_reason"] == "timeout" else "ok", wall_s=round(time.time() - t0, 1),
                         iterations=js["iterations"], core_seconds=js["core_seconds"], best_energy=js["best_energy"],
                         peak_mem_mb=js["peak_mem_mb"], stop_reason=js["stop_reason"])
            tmp.rename(out_dir / "runs" / rid)
        except KeyboardInterrupt:
            print(f"interrupted during {rid}; finished runs are kept, rerun the same command to resume")
            raise
        except Exception as e:  # keep going; the failed run is preserved for inspection
            fdir = out_dir / "failed"
            fdir.mkdir(exist_ok=True)
            (tmp / "error.txt").write_text(traceback.format_exc())
            tmp.rename(fdir / f"{rid}.{time.strftime('%Y%m%d-%H%M%S')}")
            entry.update(status="failed", wall_s=round(time.time() - t0, 1), error=repr(e))
            print(f"FAILED {rid}: {e!r}", flush=True)
        with open(out_dir / "index.jsonl", "a") as fh:
            fh.write(json.dumps(entry) + "\n")
        el = time.time() - t_grid
        print(f"--- {rid}: {entry['status']} in {entry['wall_s']:.0f}s "
              f"(iters {entry.get('iterations')}, core-s {entry.get('core_seconds', 0):.0f}); "
              f"grid elapsed {el / 60:.1f} min, {len(todo) - i} left", flush=True)
    print(f"\ngrid finished in {(time.time() - t_grid) / 3600:.2f} h")
    status(out_dir, plan(spec))


if __name__ == "__main__":
    main()
