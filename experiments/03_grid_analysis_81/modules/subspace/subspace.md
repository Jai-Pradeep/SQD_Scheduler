# Error vs subspace size (81 runs, PRELIMINARY unless the grid is complete)

Per geometry, fit log10(error) = a + slope * log10(dim) over every iteration of every run. *Residual factor* = typical multiplicative scatter around the fit. *Error ratio between levels* = how much the mean residual differs between the levels of a setting: close to 1.0 means that setting acts only through the dimension. One seed per configuration, so randomness and setting effects are mixed. [observable] dim, [derived] error and fits.

| geometry | points | slope | R^2 | residual factor | dim range |
|---|---|---|---|---|---|
| N2_1.00 | 270 | -0.45 | 0.89 | x1.09 | 28,900 - 293,764 |
| N2_1.30 | 270 | -0.48 | 0.93 | x1.09 | 22,801 - 438,244 |
| N2_2.00 | 270 | -0.41 | 0.97 | x1.04 | 25,281 - 152,881 |

**Do settings matter beyond the dimension?** (mean residual by level, as an error multiplier)

| geometry | setting | levels | error ratio between levels | per level |
|---|---|---|---|---|
| N2_1.00 | shots | 3 | 1.14 | 20000: x1.081, 50000: x0.977, 100000: x0.947 |
| N2_1.00 | b | 3 | 1.10 | 500: x0.949, 1000: x1.012, 2000: x1.041 |
| N2_1.00 | K | 3 | 1.03 | 1: x1.017, 2: x0.999, 4: x0.984 |
| N2_1.00 | t | 10 | 1.07 | 1: x0.95, 2: x0.985, 3: x1.001, 4: x1.012, 5: x1.007, 6: x1.009, 7: x1.01, 8: x1.007, 9: x1.009, 10: x1.013 |
| N2_1.30 | shots | 3 | 1.04 | 20000: x1.002, 50000: x0.981, 100000: x1.017 |
| N2_1.30 | b | 3 | 1.05 | 500: x0.977, 1000: x1.025, 2000: x0.999 |
| N2_1.30 | K | 3 | 1.14 | 1: x1.064, 2: x1.004, 4: x0.936 |
| N2_1.30 | t | 10 | 1.05 | 1: x1.029, 2: x1.005, 3: x1.009, 4: x0.999, 5: x1.002, 6: x1.0, 7: x0.998, 8: x0.986, 9: x0.988, 10: x0.984 |
| N2_2.00 | shots | 3 | 1.02 | 20000: x0.999, 50000: x1.011, 100000: x0.99 |
| N2_2.00 | b | 3 | 1.01 | 500: x0.995, 1000: x0.998, 2000: x1.006 |
| N2_2.00 | K | 3 | 1.03 | 1: x1.013, 2: x1.001, 4: x0.986 |
| N2_2.00 | t | 10 | 1.03 | 1: x1.003, 2: x0.986, 3: x0.993, 4: x0.993, 5: x0.999, 6: x1.001, 7: x1.002, 8: x1.004, 9: x1.008, 10: x1.011 |

**Cost side: solve time vs dimension** [measured], log-log fit per batch count K (K > 1 batches run concurrently on separate cores):

| K | solves | alpha (time ~ dim^alpha) | R^2 | residual factor |
|---|---|---|---|---|
| 1 | 270 | 0.62 | 0.65 | x1.36 |
| 2 | 540 | 0.67 | 0.61 | x1.43 |
| 4 | 1080 | 0.62 | 0.66 | x1.36 |
