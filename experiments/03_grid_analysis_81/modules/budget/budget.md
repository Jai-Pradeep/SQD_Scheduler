# Shared-budget allocation (81/81 runs; COMPLETE)

Jobs: N2_1.00, N2_1.30, N2_2.00, one job each, sharing one core-second budget [measured costs, additive, no contention modeled]. Normalisation scale s_g (median iteration-1 error, mHa): N2_1.00 15.9, N2_1.30 15.8, N2_2.00 48.9.

Policies: **shared fixed** (implementable, in-sample setting), **round-robin** and **greedy-gain** (implementable; replayed; greedy uses only observed energies and measured costs), **oracle** (offline, uses reference energies, **not implementable**, upper bound). Bases for round-robin and greedy are chosen in-sample per budget.

Cells: mean normalised error / worst normalised error / sum of errors mHa / jobs within best+2 mHa. Lower is better except the last.

| budget core-s | shared fixed | round-robin | greedy-gain (telemetry only) | oracle (offline, not implementable) | oracle gain vs shared fixed | share of that gain recovered by greedy |
|---|---|---|---|---|---|---|
| 17 | - | - | - | 1.544 / 1.93 / 120.4 / 0 | - | - |
| 28 | 1.355 / 1.93 / 100.0 / 0 | 1.331 / 1.93 / 98.8 / 0 | - | 0.940 / 1.06 / 79.4 / 0 | 31% | - |
| 48 | 0.897 / 1.10 / 68.9 / 0 | 0.897 / 1.10 / 68.9 / 0 | 1.051 / 1.25 / 80.4 / 0 | 0.737 / 0.79 / 61.3 / 0 | 18% | -96% |
| 80 | 0.710 / 0.84 / 55.7 / 0 | 0.710 / 0.84 / 55.7 / 0 | 0.876 / 1.01 / 75.1 / 0 | 0.635 / 0.66 / 52.1 / 0 | 11% | -221% |
| 134 | 0.692 / 0.75 / 57.5 / 0 | 0.627 / 0.68 / 51.7 / 1 | 0.692 / 0.75 / 57.5 / 0 | 0.594 / 0.66 / 50.2 / 1 | 14% | 0% |
| 225 | 0.614 / 0.68 / 49.8 / 1 | 0.586 / 0.63 / 48.5 / 1 | 0.586 / 0.63 / 48.5 / 1 | 0.559 / 0.59 / 46.1 / 1 | 9% | 52% |
| 377 | 0.556 / 0.59 / 45.4 / 2 | 0.556 / 0.59 / 45.4 / 2 | 0.552 / 0.59 / 44.7 / 2 | 0.539 / 0.56 / 44.1 / 2 | 3% | 25% |
| 633 | 0.518 / 0.55 / 43.0 / 2 | 0.518 / 0.55 / 43.0 / 2 | 0.509 / 0.55 / 42.5 / 2 | 0.504 / 0.56 / 42.4 / 2 | 3% | 65% |
| 1063 | 0.489 / 0.54 / 41.0 / 3 | 0.489 / 0.54 / 41.0 / 3 | 0.489 / 0.54 / 41.0 / 3 | 0.477 / 0.55 / 41.0 / 3 | 2% | 0% |
| 1783 | 0.489 / 0.54 / 41.0 / 3 | 0.489 / 0.54 / 41.0 / 3 | 0.478 / 0.55 / 41.1 / 3 | 0.461 / 0.54 / 39.7 / 3 | 6% | 40% |
| 2991 | 0.461 / 0.54 / 39.7 / 3 | 0.461 / 0.54 / 39.7 / 3 | 0.461 / 0.54 / 39.7 / 3 | 0.446 / 0.54 / 39.0 / 3 | 3% | 0% |
| 5019 | 0.446 / 0.54 / 39.0 / 3 | 0.446 / 0.54 / 39.0 / 3 | 0.446 / 0.54 / 39.0 / 3 | 0.446 / 0.54 / 39.0 / 3 | 0% | 0% |

**Paired check, same base setting and budget:** greedy-gain better than round-robin in 40 of 193 cases, equal in 118; median difference in mean normalised error +0.000 (negative = greedy better). Cases from the same runs are not independent.

## Caveats
- 3 jobs, all geometries of one molecule; one seed per configuration.
- The oracle can mix shots/b/K per job; greedy and round-robin only re-allocate iterations within one shared base, so part of the oracle gap is out of their reach by construction.
- Bases and the shared setting are chosen in-sample with the reference (generous to every implementable policy alike).
- No contention: concurrent jobs would slow each other; makespan and slowdown are not measured here.
