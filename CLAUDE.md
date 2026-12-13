# QCS: instructions for Claude Code

Research prototype: a scheduler for concurrent SQD (sample-based quantum diagonalization) jobs.
**Read `docs/PROBLEM.md` (what and why) and `docs/ARCHITECTURE.md` (modules, owners, data) before changing code.**

## Environment
- The code lives in WSL Ubuntu. From Windows, run commands as `wsl.exe -d Ubuntu -e bash -c 'cd <your clone> && ...'`. The clone path differs per developer (Dev A: `~/workspace/projects/QCS`; Dev B: their `SQD_Scheduler` clone).
- venv: `source venv/bin/activate` (Python 3.12). Install: `pip install -e . -r requirements-dev.txt`.
- Tests: `pytest -q` (fast, under 30 s). Real SQD solves: `pytest -q -m heavy`.

## Rules
- Reference energies (`data/<problem>/ref/`, `e_ref`) may be read **only** in `qcs/eval/`. A test enforces this.
- Never tune policies on `held_out` jobs from `data/<problem>/split.json`; never edit `split.json`.
- `qcs/types.py` is the shared contract between the two developers: do not change it without both agreeing.
- File ownership is listed in `docs/ARCHITECTURE.md`. Stay inside your own files; open an issue/PR comment for the other's.
- Quantum time is modeled (`QuantumRecord`); classical time is measured. Label every number with which one it is.
- Do not fabricate results. If a run fails or a result is negative, report it as it is.
- Do not bias results in either direction: never make a result (yours or the other developer's) look worse, or better, than it is.
- New policies go in `qcs/policies/<name>.py` and define `POLICY = <Class>`. The registry finds them by module name.
- Tests that need real solves must be marked `@pytest.mark.heavy`. Dev B's machine is light: keep default tests fast.

## Git
- Branches: `feat/runtime-<topic>` (Dev A), `feat/policy-<topic>` (Dev B). PR into `main` and keep branches short-lived.
- Commits: Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `exp:` for experiment results).
- Do not commit `results/` (gitignored). Commit small summaries and figures under `docs/results/` when they matter.
- Each developer decides who commits in their own sessions. Dev B: Claude must not commit or push; Dev B makes all commits and pushes after review. (A personal rule like this is better kept in your own gitignored `CLAUDE.local.md`.)
