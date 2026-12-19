# Monte Carlo results

50 paired seeds per method; 100 nodes; 5000 rounds; area 100.0 × 100.0 m.

| Metric | LEACH | Fuzzy LEACH | Fuzzy + Sleep |
|---|---:|---:|---:|
| FND | 2057 ± 31.01 | 2032 ± 32.26 | Not observed |
| HND | 2262 ± 7.254 | 2260 ± 7.155 | Not observed |
| LND | 2502 ± 46.6 | 2480 ± 49.61 | Not observed |
| FND (restricted) | 2057 ± 31.01 | 2032 ± 32.26 | 5000 ± 0 |
| HND (restricted) | 2262 ± 7.254 | 2260 ± 7.155 | 5000 ± 0 |
| LND (restricted) | 2502 ± 46.6 | 2480 ± 49.61 | 5000 ± 0 |
| Alive nodes at horizon | 0 ± 0 | 0 ± 0 | 100 ± 0 |
| Residual energy (J) | 0 ± 0 | 0 ± 0 | 80.54 ± 0.03871 |
| Consumed energy (J) | 100 ± 0 | 100 ± 0 | 19.46 ± 0.03871 |
| Delivered readings | 2.252e+05 ± 360.2 | 2.249e+05 ± 362 | 4.887e+04 ± 51.73 |
| Fixed-horizon demand coverage (%) | 45.04 ± 0.07203 | 44.97 ± 0.07241 | 9.774 ± 0.01035 |
| Active delivery ratio (%) | 99.5 ± 0.0745 | 99.49 ± 0.07243 | 100 ± 0 |
| Energy per delivered reading (mJ) | 0.4441 ± 0.0007099 | 0.4447 ± 0.000716 | 0.3982 ± 0.001082 |
| Delivered readings per horizon round | 45.04 ± 0.07203 | 44.97 ± 0.07241 | 9.774 ± 0.01035 |

Raw event means are conditional on observed events; they are not full lifetime estimates when censored. Restricted times are min(event time, horizon). Error bars and bands denote sample SD, not confidence intervals. Coverage uses all initial nodes × horizon as denominator. Paired differences are descriptive, not significance tests.
