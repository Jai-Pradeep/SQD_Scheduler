"""Timing sweep for the cost model: K concurrent batches x p threads x subspace size, on n2_631g_fc.

  python scripts/profile_kp.py                 # full sweep -> data/n2_631g_fc/profile_kp.csv (+ .meta.json)
  python scripts/profile_kp.py --dry-run       # list the measurements that are still missing
  python scripts/profile_kp.py --geometries N2_1.00 --b 250 500 --repeats 1   # a subset

What is measured [all MEASURED classical time; nothing quantum here]:
  For each tuning geometry, iteration-0 subspaces are built exactly as in grid_v1 (SQDJob.prepare with HF-occupancy
  recovery, symmetrize_spin, seed 11, the first SHOTS shots of the pool) for every samples_per_batch b and subspace cap
  max_dim. One prepare(b, K=4) is made per (geometry, b, max_dim); a measurement with K batches solves its first K
  subspaces CONCURRENTLY, each with p threads, through the same Executor/worker as the live runtime (core pinning,
  threadpool limits, VmHWM peak memory). Same subspaces for every (K, p), so K and p effects are not confounded with
  subspace size. The order of (K, p, repeat) inside each (geometry, b, max_dim) block is shuffled with a recorded seed.

CSV columns (one row per batch solve; read by scripts/fit_models.py):
  pool, b, max_dim, K, cores (= threads p of this batch), repeat, batch, unique_strings (CI strings per spin),
  dim (= unique_strings^2), solver_s (measured solve time of this batch, inside the worker),
  peak_mem_mb (measured peak above the worker's baseline), wall_s (measured wall time of all K concurrent batches,
  submit to last result), energy_elec (electronic energy without ecore, Ha; for sanity only), cpus, pid, shots, seed

Rules: no reference energies are read. Refuses to start while another experiment (error_cost_grid) is running, and
checks memory and load first. Finished rows are appended immediately and skipped on a rerun (resume-safe).
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import error_cost_grid as ecg  # noqa: E402  (git_info, resources_ok, versions: same preflight as grid_v1)

from qcs import DATA  # noqa: E402
from qcs.executor import Executor, physical_cores  # noqa: E402
from qcs.sampling import load_pool  # noqa: E402
from qcs.sqd_step import SQDJob  # noqa: E402
from qcs.worker import SolveTask  # noqa: E402

PROBLEM = "n2_631g_fc"
GEOMETRIES = ["N2_1.00", "N2_1.30", "N2_2.00"]  # tuning split only
B_VALUES = [250, 500, 1000, 2000]
MAX_DIMS = [None, 200]  # cap on CI strings per spin; 200 -> dim <= 40,000
KP = [(1, 1), (1, 2), (1, 4), (2, 1), (2, 2), (4, 1)]  # K*p <= 4 cores, the grid_v1 budget
TOTAL_CORES = 4
SHOTS = 50_000
SEED = 11
REPEATS = 2
FIELDS = ["pool", "b", "max_dim", "K", "cores", "repeat", "batch", "unique_strings", "dim", "solver_s", "peak_mem_mb",
          "wall_s", "energy_elec", "cpus", "pid", "shots", "seed"]


def key(pool, b, max_dim, k, p, rep):
    return (pool, int(b), "" if max_dim in (None, "", "None") else int(max_dim), int(k), int(p), int(rep))


def done_keys(path: Path) -> set:
    if not path.exists():
        return set()
    with path.open() as fh:
        rows = list(csv.DictReader(fh))
    by = {}
    for r in rows:
        kk = key(r["pool"], r["b"], r["max_dim"], r["K"], r["cores"], r["repeat"])
        by.setdefault(kk, set()).add(int(r["batch"]))
    return {kk for kk, batches in by.items() if len(batches) == kk[3]}  # all K batches present


def other_experiment_running() -> str | None:
    out = subprocess.run(["pgrep", "-af", "error_cost_grid"], capture_output=True, text=True).stdout
    lines = [l for l in out.splitlines() if "pgrep" not in l and "profile_kp" not in l]
    return lines[0] if lines else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=DATA / PROBLEM / "profile_kp.csv")
    ap.add_argument("--geometries", nargs="+", default=GEOMETRIES)
    ap.add_argument("--b", nargs="+", type=int, default=B_VALUES)
    ap.add_argument("--repeats", type=int, default=REPEATS)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    split = json.loads((DATA / PROBLEM / "split.json").read_text())
    bad = [g for g in args.geometries if g not in split["tuning"]]
    if bad:
        raise SystemExit(f"refusing non-tuning geometries {bad}")

    done = done_keys(args.out)
    plan = [(g, b, md) for g in args.geometries for b in args.b for md in MAX_DIMS]
    todo = {blk: [(k, p, r) for (k, p), r in itertools.product(KP, range(args.repeats))
                  if key(*blk, k, p, r) not in done] for blk in plan}
    n_todo = sum(len(v) for v in todo.values())
    print(f"profile_kp: {len(plan)} blocks x {len(KP)} (K,p) x {args.repeats} repeats; {n_todo} measurements to do")
    if args.dry_run:
        for blk, items in todo.items():
            if items:
                print("  ", blk, items)
        return
    if n_todo == 0:
        return

    other = other_experiment_running()
    if other:
        raise SystemExit(f"another experiment is running, refusing to profile (timings would be contaminated): {other}")
    physical = len(physical_cores())
    pre = dict(cores_needed=TOTAL_CORES, min_mem_available_mb=2500, max_load_per_core=0.5)
    r0, problems = ecg.resources_ok(pre, physical)
    print(f"preflight: {r0}, physical cores {physical}")
    if problems:
        raise SystemExit("preflight failed: " + "; ".join(problems))

    meta_path = args.out.with_suffix(".meta.json")
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {"sessions": []}
    meta.update(problem=PROBLEM, geometries=GEOMETRIES, b_values=B_VALUES, max_dims=MAX_DIMS, kp=KP,
                total_cores=TOTAL_CORES, shots=SHOTS, seed=SEED, repeats=REPEATS, columns=FIELDS,
                notes="all times MEASURED (classical); iteration-0 subspaces as in grid_v1; K batches solved "
                      "concurrently with p threads each, pinned to distinct physical cores by qcs.executor")
    meta["sessions"].append(dict(started=time.strftime("%Y-%m-%dT%H:%M:%S%z"), git=ecg.git_info(),
                                 versions=ecg.versions(), host=dict(node=platform.node(),
                                 platform=platform.platform(), cpu=_cpu_model(), physical_cores=physical, **r0),
                                 args=dict(geometries=args.geometries, b=args.b, repeats=args.repeats)))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(meta, indent=1))

    new_file = not args.out.exists()
    ex = Executor(TOTAL_CORES)
    ex.warmup()
    rng = np.random.default_rng(SEED)
    try:
        with args.out.open("a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDS)
            if new_file:
                w.writeheader()
            for (g, b, md), items in todo.items():
                if not items:
                    continue
                pool = load_pool(PROBLEM, g)
                job = SQDJob(g, pool, seed=SEED, symmetrize_spin=True)
                job.add_shots(SHOTS)
                prep = job.prepare(b, 4, md)
                dims = [len(sa) * len(sb) for sa, sb in prep.subspaces]
                print(f"\n{g} b={b} max_dim={md}: dims {dims}, prep {prep.prep_s:.2f}s", flush=True)
                order = [items[i] for i in rng.permutation(len(items))]
                for k, p, rep in order:
                    ecg.wait_for_resources(dict(pre, max_load_per_core=1.0), physical)  # only guards memory here
                    cpus_all = ex.slots
                    tasks, futs = [], []
                    t0 = time.perf_counter()
                    for i in range(k):
                        cpus = cpus_all.allocate(p)
                        sa, sb = prep.subspaces[i]
                        t = SolveTask(g, 0, i, sa, sb, pool.hcore, pool.eri, pool.norb, pool.nelec, threads=p,
                                      cpus=cpus)
                        tasks.append(t)
                        futs.append(ex.submit(t))
                    outs = [f.result() for f in futs]
                    wall = time.perf_counter() - t0
                    for t in tasks:
                        cpus_all.release(t.cpus)
                    for t, o in zip(tasks, outs):
                        w.writerow(dict(pool=g, b=b, max_dim="" if md is None else md, K=k, cores=p, repeat=rep,
                                        batch=o.batch, unique_strings=o.n_strings, dim=o.dim, solver_s=o.solve_s,
                                        peak_mem_mb=o.peak_mem_mb, wall_s=wall, energy_elec=o.energy,
                                        cpus=" ".join(map(str, t.cpus)), pid=o.pid, shots=SHOTS, seed=SEED))
                    fh.flush()
                    print(f"  K={k} p={p} rep={rep}: solve " + "/".join(f"{o.solve_s:.2f}" for o in outs)
                          + f" s, wall {wall:.2f} s, peak " + "/".join(f"{o.peak_mem_mb:.0f}" for o in outs) + " MB",
                          flush=True)
    finally:
        ex.shutdown()
        meta["sessions"][-1]["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        meta_path.write_text(json.dumps(meta, indent=1))
    print(f"\nwrote {args.out}")


def _cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor()


if __name__ == "__main__":
    main()
