"""Small, interpretable models that policies use to predict the value and cost of their choices.

All of them read only telemetry (JobView / IterationRecord) and profiling data. None of them reads reference energies.

  novelty      value of more shots: Good-Turing missing mass and the Good-Toulmin estimate of new strings
  batches      value of more batches: expected minimum of K Gaussian batch energies
  cost         solve time t(d, p) and peak memory of one batch (fitted offline, per-job scale learned online)
  convergence  gain ratio, predicted remaining gain and the stopping rule
"""
