# Shared-budget allocation (21/81 runs; PRELIMINARY)

Jobs: N2_1.00, N2_1.30, N2_2.00, one job each, sharing one core-second budget [measured costs, additive, no contention modeled]. Normalisation scale s_g (median iteration-1 error, mHa): N2_1.00 17.8, N2_1.30 24.3, N2_2.00 52.7.

Policies: **shared fixed** (implementable, in-sample setting), **round-robin** and **greedy-gain** (implementable; replayed; greedy uses only observed energies and measured costs), **oracle** (offline, uses reference energies, **not implementable**, upper bound). Bases for round-robin and greedy are chosen in-sample per budget.

Cells: mean normalised error / worst normalised error / sum of errors mHa / jobs within best+2 mHa. Lower is better except the last.

| budget core-s | shared fixed | round-robin | greedy-gain (telemetry only) | oracle (offline, not implementable) | oracle gain vs shared fixed | share of that gain recovered by greedy |
|---|---|---|---|---|---|---|
| 17 | - | - | - | 1.239 / 1.32 / 120.4 / 0 | - | - |
| 26 | 1.066 / 1.26 / 100.0 / 0 | 1.045 / 1.26 / 98.8 / 0 | - | 0.918 / 1.00 / 89.2 / 0 | 14% | - |
| 40 | 1.066 / 1.26 / 100.0 / 0 | 0.896 / 1.00 / 88.0 / 0 | - | 0.864 / 0.94 / 81.4 / 0 | 19% | - |
| 62 | 0.848 / 0.88 / 80.4 / 0 | 0.836 / 0.86 / 79.7 / 0 | 0.818 / 0.88 / 78.2 / 0 | 0.808 / 0.94 / 77.1 / 0 | 5% | 76% |
| 96 | 0.781 / 0.84 / 73.6 / 0 | 0.757 / 0.78 / 72.3 / 0 | 0.746 / 0.83 / 72.2 / 0 | 0.733 / 0.83 / 70.2 / 0 | 6% | 74% |
| 149 | 0.708 / 0.77 / 67.2 / 0 | 0.671 / 0.73 / 64.8 / 0 | 0.701 / 0.84 / 65.7 / 0 | 0.661 / 0.73 / 64.1 / 0 | 7% | 15% |
| 230 | 0.641 / 0.71 / 61.3 / 0 | 0.620 / 0.68 / 60.2 / 1 | 0.620 / 0.68 / 60.2 / 1 | 0.608 / 0.71 / 60.5 / 1 | 5% | 64% |
| 355 | 0.589 / 0.65 / 57.2 / 1 | 0.575 / 0.65 / 56.5 / 1 | 0.586 / 0.63 / 55.9 / 2 | 0.570 / 0.61 / 54.9 / 2 | 3% | 15% |
| 549 | 0.559 / 0.61 / 54.1 / 2 | 0.559 / 0.61 / 54.1 / 2 | 0.559 / 0.61 / 54.1 / 2 | 0.547 / 0.61 / 53.2 / 2 | 2% | 0% |
| 848 | 0.559 / 0.61 / 54.1 / 2 | 0.559 / 0.61 / 54.1 / 2 | 0.559 / 0.61 / 54.1 / 2 | 0.523 / 0.61 / 51.6 / 3 | 6% | 0% |
| 1310 | 0.559 / 0.61 / 54.1 / 2 | 0.559 / 0.61 / 54.1 / 2 | 0.559 / 0.61 / 54.1 / 2 | 0.515 / 0.61 / 51.0 / 3 | 8% | 0% |
| 2024 | 0.532 / 0.67 / 54.1 / 2 | 0.532 / 0.67 / 54.1 / 2 | 0.532 / 0.67 / 54.1 / 2 | 0.510 / 0.61 / 50.7 / 3 | 4% | 0% |

**Paired check, same base setting and budget:** greedy-gain better than round-robin in 13 of 53 cases, equal in 27; median difference in mean normalised error +0.000 (negative = greedy better). Cases from the same runs are not independent.

## Caveats
- 3 jobs, all geometries of one molecule; one seed per configuration.
- The oracle can mix shots/b/K per job; greedy and round-robin only re-allocate iterations within one shared base, so part of the oracle gap is out of their reach by construction.
- Bases and the shared setting are chosen in-sample with the reference (generous to every implementable policy alike).
- No contention: concurrent jobs would slow each other; makespan and slowdown are not measured here.
