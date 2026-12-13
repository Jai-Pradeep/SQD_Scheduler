"""One SQD validation run on the converted hardware samples, using the UNMODIFIED qcs stepper and worker.

    PYTHONPATH=<QCS-grid> python run_sqd.py --iterations 10 --out results/run_main

Settings (approved plan): all 100k shots, samples_per_batch=1000, num_batches=1, max_dim=2000 strings per spin
(d <= 4M), seed 11, 4 threads on 4 physical cores. Safeguards: a solve is killed after 900 s or if the worker's RSS
exceeds 5000 MB. Recovery statistics are computed on a deep copy of the job's RNG (so the run itself is unchanged);
the prepared subspace is asserted to be identical to the one the statistics describe.

All times are MEASURED locally (this laptop). There is no QPU time. No reference energy is read.
"""
import argparse
import copy
import importlib.metadata
import json
import os
import platform
import signal
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import numpy as np
from pyscf import ao2mo
from pyscf.tools import fcidump
from qiskit_addon_sqd.configuration_recovery import recover_configurations
from qiskit_addon_sqd.fermion import batch_to_ci_strings
from qiskit_addon_sqd.subsampling import subsample

from qcs.sampling import Pool
from qcs.sqd_step import BatchResult, SQDJob, apply_shape_constraints
from qcs.worker import SolveTask, init_worker, run_solve, warmup

R = Path(__file__).resolve().parents[1]
B, K, MAX_DIM, SEED, THREADS = 1000, 1, 2000, 11, 4
TIMEOUT_S, MEM_LIMIT_MB = 900, 5000
CLK = os.sysconf("SC_CLK_TCK")


def physical_cores(n):
    seen, cores = set(), []
    for c in sorted(int(p.name[3:]) for p in Path("/sys/devices/system/cpu").glob("cpu[0-9]*")):
        sib = (Path(f"/sys/devices/system/cpu/cpu{c}/topology/thread_siblings_list")).read_text().strip()
        if sib not in seen:
            seen.add(sib); cores.append(c)
    return tuple(cores[:n])


def proc_cpu_s(pid):
    f = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return (int(f[11]) + int(f[12])) / CLK  # utime + stime of the worker process (all threads)


def proc_rss_mb(pid):
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith("VmRSS"):
            return int(line.split()[1]) / 1024
    return float("nan")


def load_pool(samples: Path = R / "data/hw_N2_1.0975.npz") -> Pool:
    fd = fcidump.read(str(R / "downloads/R_16_1.00_fcidump.txt"), verbose=False)
    norb = fd["NORB"]
    z = np.load(samples, allow_pickle=False)
    return Pool(problem="hw_n2_631g", name="N2_1.0975_hw", hcore=np.asarray(fd["H1"]),
                eri=ao2mo.restore(1, fd["H2"], norb), ecore=float(fd["ECORE"]), norb=norb,
                nelec=(fd["NELEC"] // 2, fd["NELEC"] // 2), alpha=z["shot_alpha"].astype(np.int64),
                beta=z["shot_beta"].astype(np.int64), p_flip=float("nan"))


def valid_rows(bm, norb, na, nb):
    return (bm[:, norb:].sum(1) == na) & (bm[:, :norb].sum(1) == nb)


def recovery_stats(job: SQDJob):
    """Replay prepare()'s recovery + subsample + CI-string steps on a COPY of the RNG."""
    rng = copy.deepcopy(job.rng)
    raw, probs = job.raw()
    na, nb = job.nelec
    rec, p = recover_configurations(raw, probs, job.occupancies, na, nb, rand_seed=rng)
    st = dict(n_raw_unique=int(len(raw)), n_raw_valid=int(valid_rows(raw, job.norb, na, nb).sum()),
              n_recovered_rows=int(len(rec)), n_recovered_unique=int(len(np.unique(rec, axis=0))),
              recovered_all_valid=bool(valid_rows(rec, job.norb, na, nb).all()),
              n_recovered_valid=int(valid_rows(rec, job.norb, na, nb).sum()))
    if rec.shape == raw.shape:
        hd = (rec != raw).sum(1)
        st.update(rows_changed=int((hd > 0).sum()), frac_rows_changed=float((hd > 0).mean()),
                  hamming_moved_mean_changed=float(hd[hd > 0].mean()) if (hd > 0).any() else 0.0,
                  hamming_moved_hist={int(k): int(v) for k, v in zip(*np.unique(hd, return_counts=True))})
    batches = subsample(rec, p, samples_per_batch=B, num_batches=K, rand_seed=rng)
    pre, post = [], []
    for batch in batches:
        sa, sb = batch_to_ci_strings(batch, job.norb, job.carry_a, job.carry_b, symmetrize_spin=job.symmetrize_spin)
        pre.append((len(np.unique(sa)), len(np.unique(sb)), int(len(np.unique(batch, axis=0)))))
        post.append(apply_shape_constraints(sa, sb, MAX_DIM, job.symmetrize_spin))
    st["batch_unique_bitstrings"] = [x[2] for x in pre]
    st["strings_precap"] = [x[0] for x in pre]
    st["dim_precap"] = [x[0] * x[1] for x in pre]
    return st, post


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iterations", type=int, default=10)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--samples", type=Path, default=R / "data/hw_N2_1.0975.npz")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    pool = load_pool(args.samples)
    job = SQDJob("N2_1.0975_hw", pool, seed=SEED)
    job.add_shots(pool.size)
    cpus = physical_cores(THREADS)
    env = dict(samples=str(args.samples), python=sys.version, platform=platform.platform(), cpus=cpus, settings=dict(
        shots=pool.size, samples_per_batch=B, num_batches=K, max_dim=MAX_DIM, seed=SEED, threads=THREADS,
        timeout_s=TIMEOUT_S, mem_limit_mb=MEM_LIMIT_MB),
        qcs_code=subprocess.run(["git", "-C", os.environ.get("PYTHONPATH", ""), "rev-parse", "HEAD"],
                                capture_output=True, text=True).stdout.strip(),
        packages={m: importlib.metadata.version(m) for m in ("numpy", "pyscf", "qiskit-addon-sqd", "scipy")})
    (args.out / "env.json").write_text(json.dumps(env, indent=1))
    log = open(args.out / "iterations.jsonl", "w")
    status = "completed"
    with ProcessPoolExecutor(1, mp_context=get_context("spawn"), initializer=init_worker) as ex:
        pid = ex.submit(warmup, 0.1).result()
        for it in range(args.iterations):
            stats, post = recovery_stats(job)
            carry_in = int(len(job.carry_a))
            prep = job.prepare(B, K, max_dim=MAX_DIM)
            for (pa, pb), (qa, qb) in zip(prep.subspaces, post):
                assert np.array_equal(pa, qa) and np.array_equal(pb, qb), "stats do not match the run's subspace"
            results, batches = [], []
            for bi, (sa, sb) in enumerate(prep.subspaces):
                task = SolveTask(job.job_id, it, bi, sa, sb, pool.hcore, pool.eri, pool.norb, pool.nelec,
                                 threads=THREADS, cpus=cpus)
                c0, t0, peak_rss = proc_cpu_s(pid), time.perf_counter(), 0.0
                fut = ex.submit(run_solve, task)
                while not fut.done():
                    time.sleep(0.5)
                    peak_rss = max(peak_rss, proc_rss_mb(pid))
                    el = time.perf_counter() - t0
                    if el > TIMEOUT_S or peak_rss > MEM_LIMIT_MB:
                        os.kill(pid, signal.SIGKILL)
                        status = f"aborted: iteration {it} batch {bi}, elapsed {el:.0f} s, rss {peak_rss:.0f} MB"
                        break
                if status != "completed":
                    break
                so = fut.result()
                cpu = proc_cpu_s(pid) - c0
                results.append(BatchResult(so.energy, so.occupancies, so.carryover))
                batches.append(dict(dim=so.dim, n_strings=so.n_strings, energy_total=so.energy + pool.ecore,
                                    solve_s=so.solve_s, wall_s=time.perf_counter() - t0, cpu_s=cpu,
                                    peak_mem_mb_above_rss0=so.peak_mem_mb, worker_peak_rss_mb=peak_rss,
                                    carryover_out=int(len(so.carryover[0]))))
            if status != "completed":
                break
            i_best, e_it = job.finish(results)
            rec = dict(iteration=it, shots_used=prep.shots_used, valid_fraction_raw=prep.valid_fraction,
                       n_unique_raw_bitstrings=prep.n_unique_bitstrings, carryover_in=carry_in,
                       recovery=stats, strings_postcap=[len(s[0]) for s in prep.subspaces],
                       dim_postcap=[len(s[0]) * len(s[1]) for s in prep.subspaces], prep_s=prep.prep_s,
                       batches=batches, energy=e_it, best_energy=job.best_energy, chosen_batch=i_best)
            log.write(json.dumps(rec) + "\n"); log.flush()
            print(f"it {it}: d_pre={stats['dim_precap']} d={rec['dim_postcap']} E={e_it:.8f} "
                  f"solve={batches[0]['solve_s']:.1f}s cpu={batches[0]['cpu_s']:.1f}s "
                  f"rss={batches[0]['worker_peak_rss_mb']:.0f}MB prep={prep.prep_s:.1f}s "
                  f"changed={stats.get('frac_rows_changed')}", flush=True)
    (args.out / "summary.json").write_text(json.dumps(dict(status=status, iterations_done=job.iteration,
                                                           best_energy=job.best_energy), indent=1))
    print("status:", status)


if __name__ == "__main__":
    main()
