# Error vs subspace size (21 runs, PRELIMINARY unless the grid is complete)

Per geometry, fit log10(error) = a + slope * log10(dim) over every iteration of every run. *Residual factor* = typical multiplicative scatter around the fit. *Error ratio between levels* = how much the mean residual differs between the levels of a setting: close to 1.0 means that setting acts only through the dimension. One seed per configuration, so randomness and setting effects are mixed. [observable] dim, [derived] error and fits.

| geometry | points | slope | R^2 | residual factor | dim range |
|---|---|---|---|---|---|
| N2_1.00 | 70 | -0.39 | 0.82 | x1.07 | 28,900 - 136,161 |
| N2_1.30 | 70 | -0.55 | 0.90 | x1.09 | 22,801 - 148,225 |
| N2_2.00 | 70 | -0.39 | 0.86 | x1.06 | 25,281 - 98,596 |

**Do settings matter beyond the dimension?** (mean residual by level, as an error multiplier)

| geometry | setting | levels | error ratio between levels | per level |
|---|---|---|---|---|
| N2_1.00 | shots | 3 | 1.11 | 20000: x1.062, 50000: x0.956, 100000: x0.955 |
| N2_1.00 | K | 3 | 1.03 | 1: x1.015, 2: x0.996, 4: x0.981 |
| N2_1.00 | t | 10 | 1.11 | 1: x0.928, 2: x0.966, 3: x1.009, 4: x1.011, 5: x1.015, 6: x1.027, 7: x1.018, 8: x1.016, 9: x1.005, 10: x1.009 |
| N2_1.30 | shots | 3 | 1.07 | 20000: x1.012, 50000: x0.974, 100000: x1.046 |
| N2_1.30 | K | 3 | 1.15 | 1: x1.064, 2: x0.987, 4: x0.923 |
| N2_1.30 | t | 10 | 1.07 | 1: x1.008, 2: x0.991, 3: x1.008, 4: x0.979, 5: x0.968, 6: x0.985, 7: x1.003, 8: x1.005, 9: x1.02, 10: x1.034 |
| N2_2.00 | shots | 3 | 1.02 | 20000: x0.988, 50000: x1.011, 100000: x1.004 |
| N2_2.00 | K | 3 | 1.07 | 1: x1.019, 2: x1.017, 4: x0.956 |
| N2_2.00 | t | 10 | 1.08 | 1: x1.057, 2: x0.981, 3: x0.988, 4: x0.986, 5: x0.995, 6: x1.005, 7: x0.998, 8: x0.999, 9: x0.998, 10: x0.997 |

**Cost side: solve time vs dimension** [measured], log-log fit per batch count K (K > 1 batches run concurrently on separate cores):

| K | solves | alpha (time ~ dim^alpha) | R^2 | residual factor |
|---|---|---|---|---|
| 1 | 90 | 0.53 | 0.45 | x1.33 |
| 2 | 120 | 0.51 | 0.49 | x1.29 |
| 4 | 240 | 0.51 | 0.51 | x1.29 |
