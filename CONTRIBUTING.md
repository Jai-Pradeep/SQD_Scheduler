# Working together

## Branches
- `main`: always passes `pytest -q`. Changes arrive only through pull requests.
- `foundation`: the initial scaffold; merge it first.
- Dev A: `feat/runtime-<topic>` (workload, runtime, live experiments, configs).
- Dev B: `feat/policy-<topic>` (models, policies, replay simulator, evaluation).
- Keep branches short (under a day). Merge into `main` at least twice a day, and rebase on `main` before opening a PR.

## Ownership
File owners are listed in `docs/ARCHITECTURE.md`. `qcs/types.py` is shared: change it only in a PR both developers approve, and update `docs/ARCHITECTURE.md` in the same PR.

## Commits
Conventional Commits: `feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `exp:` (experiment data or results). Run `pytest -q` before each commit.

## Data and results
- `data/` is committed: pools, references, profiles and small telemetry samples for the replay simulator. Never change an existing pool after results have been produced with it. Add new ones instead.
- `results/` is gitignored. Copy only what matters (summary, figure, a short markdown write-up) to `docs/results/`.
- Every figure or number in a write-up must say which command and config produced it.

## Integration checkpoints (48-hour plan)
1. Around hour 6: `foundation` is merged; both developers branch from `main`.
2. Around hour 20: Dev A commits `profile_kp.csv` and the first telemetry; Dev B switches the replay simulator to them.
3. Around hour 26: Dev B's `goodput` policy is merged; Dev A runs it live against `fixed` on `configs/main3.toml`.
4. Around hour 40: headroom study, held-out comparison, figures; freeze the code.
