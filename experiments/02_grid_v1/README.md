# grid_v1: supporting files

The 81 runs themselves (config, telemetry, summary per run, index, manifests) are committed unchanged under
`data/n2_631g_fc/telemetry/grid_v1/`; the dataset note is `data/n2_631g_fc/telemetry/grid_v1.SNAPSHOT.md`.

- `runner_logs/grid_v1.log`: the complete runner log: the original launch (runs 1–64 and the cut-off run 65), then the restart (the remaining 17 runs). Ends with "81/81 runs finished" and a runner wall total of 18.09 h, which includes the host-standby gaps.
- `runner_logs/grid_v1.until-20261213-1347.log`: a copy of the same log saved at the interruption (2026-12-13 13:47).
- `interrupted_attempt/`: the partial telemetry of run 65 cut off by host sleep; excluded from the dataset and re-run.
