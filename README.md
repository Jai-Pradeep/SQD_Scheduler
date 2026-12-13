# QCS: progress-aware allocation of quantum samples and classical processors

A scheduler for concurrent **SQD** (sample-based quantum diagonalization) jobs. Each iteration it decides how many quantum shots to request, the subspace size and number of batches, and how many CPU threads each job gets. The goal is the same accuracy at lower cost, without per-molecule tuning.

- What and why: [docs/PROBLEM.md](docs/PROBLEM.md)
- How it is built: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- Team workflow: [CONTRIBUTING.md](CONTRIBUTING.md); handoff prompts in [docs/handoff/](docs/handoff/)

## Setup (Linux or WSL2; PySCF does not install natively on Windows)

```bash
python3 -m venv venv && source venv/bin/activate
pip install --upgrade pip
pip install -e . -r requirements-dev.txt
pytest -q                     # fast tests, under 30 s
pytest -q -m heavy            # also the real-solve equivalence test on the 12-orbital problem
```

## Data

The sample pools for all problems are committed under `data/<problem>/pools/`, and exact references under `data/<problem>/ref/` (evaluation only). To regenerate:

```bash
python scripts/gen_pools.py --problem n2_sto6g --bonds 1.0 1.2 --shots 100000 --p-flip 0     # seconds
python scripts/gen_pools.py --problem n2_cas12 --shots 200000 --p-flip 0.01                 # ~1-2 min incl. FCI
python scripts/gen_pools.py --problem n2_631g_fc --shots 200000 --p-flip 0.01 --no-ref      # ~2 min
OMP_NUM_THREADS=4 python scripts/gen_pools.py --problem n2_631g_fc --ref-only --ref-max-memory 5000  # ~7 min per geometry
```

## Run

```bash
python scripts/run_experiment.py configs/smoke.toml      # tutorial's N2/STO-6G: ~0.13 mHa error with the committed pool, a few seconds
                                                         # (an earlier recorded run gave 18.5 mHa: experiments/README.md §1)
python scripts/run_experiment.py configs/demo3.toml      # 3 jobs, 12 orbitals, 6 cores: ~1 min
python scripts/run_experiment.py configs/main3.toml      # 3 jobs, 16 orbitals (main problem): several minutes
python scripts/run_experiment.py configs/demo3.toml --policy fixed --param num_batches=4
python -m qcs.eval.metrics results/<run_dir>             # metrics table again for a saved run
```

Each run writes `results/<timestamp>_<config>_<policy>/` with `config.json`, `telemetry.jsonl` (one event per line) and `summary.json`.

## Legacy

`scripts/trial_sqd.py`, `make_pools.py`, `profile_solver.py`, `fit_cost_model.py`, `sched/cost_model.py` and `data/{pools,ref,profile*.csv,cost_model.json}` are the first trial. It used a stand-in sampler with no batches and no configuration recovery. They are kept for reference; new work uses the `qcs` package.
