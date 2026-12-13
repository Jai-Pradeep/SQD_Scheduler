# Error vs subspace size (54 runs, PRELIMINARY unless the grid is complete)

Per geometry, fit log10(error) = a + slope * log10(dim) over every iteration of every run. *Residual factor* = typical multiplicative scatter around the fit. *Error ratio between levels* = how much the mean residual differs between the levels of a setting: close to 1.0 means that setting acts only through the dimension. One seed per configuration, so randomness and setting effects are mixed. [observable] dim, [derived] error and fits.

| geometry | points | slope | R^2 | residual factor | dim range |
|---|---|---|---|---|---|
| N2_1.00 | 180 | -0.45 | 0.84 | x1.09 | 28,900 - 233,289 |
| N2_1.30 | 180 | -0.47 | 0.91 | x1.09 | 22,801 - 276,676 |
| N2_2.00 | 180 | -0.42 | 0.96 | x1.04 | 25,281 - 145,161 |

**Do settings matter beyond the dimension?** (mean residual by level, as an error multiplier)

| geometry | setting | levels | error ratio between levels | per level |
|---|---|---|---|---|
| N2_1.00 | shots | 3 | 1.15 | 20000: x1.09, 50000: x0.972, 100000: x0.944 |
| N2_1.00 | b | 2 | 1.06 | 500: x0.97, 1000: x1.03 |
| N2_1.00 | K | 3 | 1.05 | 1: x1.026, 2: x0.996, 4: x0.978 |
| N2_1.00 | t | 10 | 1.09 | 1: x0.932, 2: x0.984, 3: x1.01, 4: x1.017, 5: x1.011, 6: x1.011, 7: x1.009, 8: x1.008, 9: x1.009, 10: x1.013 |
| N2_1.30 | shots | 3 | 1.03 | 20000: x1.006, 50000: x0.98, 100000: x1.014 |
| N2_1.30 | b | 2 | 1.04 | 500: x0.98, 1000: x1.02 |
| N2_1.30 | K | 3 | 1.13 | 1: x1.053, 2: x1.016, 4: x0.934 |
| N2_1.30 | t | 10 | 1.05 | 1: x1.04, 2: x1.0, 3: x1.006, 4: x0.989, 5: x0.989, 6: x0.99, 7: x0.992, 8: x0.992, 9: x1.001, 10: x1.002 |
| N2_2.00 | shots | 3 | 1.03 | 20000: x0.996, 50000: x1.018, 100000: x0.986 |
| N2_2.00 | b | 2 | 1.00 | 500: x0.998, 1000: x1.002 |
| N2_2.00 | K | 3 | 1.04 | 1: x1.02, 2: x1.001, 4: x0.979 |
| N2_2.00 | t | 10 | 1.03 | 1: x1.005, 2: x0.981, 3: x0.993, 4: x0.992, 5: x0.999, 6: x1.003, 7: x1.003, 8: x1.004, 9: x1.009, 10: x1.011 |

**Cost side: solve time vs dimension** [measured], log-log fit per batch count K (K > 1 batches run concurrently on separate cores):

| K | solves | alpha (time ~ dim^alpha) | R^2 | residual factor |
|---|---|---|---|---|
| 1 | 180 | 0.63 | 0.61 | x1.34 |
| 2 | 360 | 0.61 | 0.55 | x1.38 |
| 4 | 720 | 0.58 | 0.56 | x1.35 |
