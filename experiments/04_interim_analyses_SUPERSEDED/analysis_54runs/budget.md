# Shared-budget allocation (54/81 runs; PRELIMINARY)

Jobs: N2_1.00, N2_1.30, N2_2.00, one job each, sharing one core-second budget [measured costs, additive, no contention modeled]. Normalisation scale s_g (median iteration-1 error, mHa): N2_1.00 16.3, N2_1.30 19.9, N2_2.00 51.2.

Policies: **shared fixed** (implementable, in-sample setting), **round-robin** and **greedy-gain** (implementable; replayed; greedy uses only observed energies and measured costs), **oracle** (offline, uses reference energies, **not implementable**, upper bound). Bases for round-robin and greedy are chosen in-sample per budget.

Cells: mean normalised error / worst normalised error / sum of errors mHa / jobs within best+2 mHa. Lower is better except the last.

| budget core-s | shared fixed | round-robin | greedy-gain (telemetry only) | oracle (offline, not implementable) | oracle gain vs shared fixed | share of that gain recovered by greedy |
|---|---|---|---|---|---|---|
| 17 | - | - | - | 1.378 / 1.53 / 120.4 / 0 | - | - |
| 27 | 1.197 / 1.53 / 100.0 / 0 | 1.173 / 1.53 / 98.8 / 0 | - | 0.942 / 1.03 / 84.0 / 0 | 21% | - |
| 45 | 0.803 / 0.87 / 68.9 / 0 | 0.803 / 0.87 / 68.9 / 0 | 0.942 / 0.99 / 80.4 / 0 | 0.777 / 0.82 / 66.4 / 0 | 3% | -543% |
| 73 | 0.803 / 0.87 / 68.9 / 0 | 0.711 / 0.76 / 63.7 / 0 | 0.880 / 0.96 / 74.2 / 0 | 0.700 / 0.73 / 62.1 / 0 | 13% | -75% |
| 118 | 0.695 / 0.71 / 61.3 / 0 | 0.670 / 0.71 / 59.9 / 0 | 0.670 / 0.71 / 59.9 / 0 | 0.657 / 0.70 / 57.4 / 0 | 5% | 66% |
| 192 | 0.650 / 0.74 / 55.6 / 0 | 0.636 / 0.70 / 57.8 / 0 | 0.650 / 0.69 / 57.5 / 0 | 0.608 / 0.66 / 54.9 / 1 | 7% | 2% |
| 312 | 0.606 / 0.69 / 51.8 / 0 | 0.558 / 0.58 / 49.4 / 1 | 0.603 / 0.69 / 51.2 / 0 | 0.558 / 0.58 / 49.4 / 1 | 8% | 7% |
| 508 | 0.535 / 0.54 / 47.0 / 2 | 0.514 / 0.54 / 45.8 / 2 | 0.532 / 0.55 / 46.7 / 2 | 0.512 / 0.54 / 45.7 / 2 | 4% | 16% |
| 825 | 0.500 / 0.53 / 44.5 / 3 | 0.497 / 0.53 / 44.4 / 3 | 0.499 / 0.53 / 44.5 / 3 | 0.493 / 0.53 / 44.2 / 3 | 1% | 15% |
| 1342 | 0.497 / 0.53 / 44.4 / 3 | 0.497 / 0.53 / 44.4 / 3 | 0.497 / 0.53 / 44.4 / 3 | 0.477 / 0.53 / 43.2 / 3 | 4% | 0% |
| 2181 | 0.493 / 0.54 / 44.5 / 3 | 0.493 / 0.54 / 44.5 / 3 | 0.493 / 0.55 / 44.8 / 3 | 0.463 / 0.53 / 42.4 / 3 | 6% | -0% |
| 3546 | 0.466 / 0.52 / 42.4 / 3 | 0.466 / 0.52 / 42.4 / 3 | 0.466 / 0.52 / 42.4 / 3 | 0.460 / 0.52 / 42.1 / 3 | 1% | 0% |

**Paired check, same base setting and budget:** greedy-gain better than round-robin in 24 of 129 cases, equal in 70; median difference in mean normalised error +0.000 (negative = greedy better). Cases from the same runs are not independent.

## Caveats
- 3 jobs, all geometries of one molecule; one seed per configuration.
- The oracle can mix shots/b/K per job; greedy and round-robin only re-allocate iterations within one shared base, so part of the oracle gap is out of their reach by construction.
- Bases and the shared setting are chosen in-sample with the reference (generous to every implementable policy alike).
- No contention: concurrent jobs would slow each other; makespan and slowdown are not measured here.
