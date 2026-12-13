"""Replay simulator: runs any Policy in virtual time without SQD solves (fast sweeps on a laptop).

  pool       shot pools loaded with numpy only; string statistics; a proxy for the subspace size of a batch
  energy     where replayed energies come from: recorded telemetry (preferred) or a synthetic curve
  replay     the discrete-event loop (same Policy API, same validation and output format as qcs.runtime)

Everything classical in a replay (solve, prep, overhead, memory) is MODELED, not measured; summaries say so.
"""
