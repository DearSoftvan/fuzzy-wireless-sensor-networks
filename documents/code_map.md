# Code map and calculation paths

A defense-oriented guide to the delivered Python modules. Function names are taken from the source files, not inferred from the article.

## Fuzzy laboratory

| Module | Entry function | Role |
|---|---|---|
| `controllers/mobility_controller.py` | `mobility_factor(speed, pause, steps)` | Triangle memberships, 9 rules, mobility centroid |
| `controllers/sleeping_controller.py` | `sleeping_time(throughput, battery, steps)` | Trapezoid memberships, 9 reconstructed rules, sleep centroid |
| `controllers/cluster_head_controller.py` | `cluster_head_score(energy, sleeping, mobility, steps)` | 27 rules, CH suitability centroid |
| `controllers/cluster_head_controller.py` | `integrated_score(energy, throughput, speed, pause, steps)` | Battery mapping and integration of the three controllers |

The standalone controllers compute membership degrees, rule strengths using MIN, clipped output sets and MAX aggregation. Their numerical centroid is the first moment divided by the area (trapezoidal integration). Inspect the rule trace to connect any output to the exact active rule. `steps` defaults to 10,000 in the laboratory.

## Network simulation

| Module | Function | Role |
|---|---|---|
| `simulation/energy_model.py` | `tx_energy`, `rx_energy`, `aggregation_energy` | Radio energy cost in joules |
| `simulation/energy_model.py` | `remaining_energy` | Nonnegative energy after debiting cost |
| `simulation/leach_simulation.py` | `deploy`, `new_waypoint`, `move` | Initial positions and Random Waypoint motion |
| `simulation/leach_simulation.py` | `threshold`, `choose_heads` | LEACH election and epoch rotation |
| `simulation/leach_simulation.py` | `communicate` | Nearest-CH assignment, transmission, reception, aggregation, delivery accounting |
| `simulation/leach_simulation.py` | `simulate`, `summarize`, `write_csv` | Round loop, metrics and CSV output |
| `simulation/fuzzy_leach_simulation.py` | `sleep_value`, `mobility_value`, `fast_score` | Compute the three fuzzy quantities in the network loop |
| `simulation/fuzzy_leach_simulation.py` | `output_grid`, `sampled_centroid` | Cached membership ordinates and sampled centroid |
| `simulation/fuzzy_leach_simulation.py` | `choose_fuzzy_heads` | Draw leader count using LEACH threshold, rank eligible nodes by fuzzy score |
| `simulation/fuzzy_leach_simulation.py` | `simulate`, `metrics` | Optional awake/sleep schedule, shared radio accounting, demand metrics |

Important distinction: the network simulation reuses the published/reconstructed membership definitions and rules but employs faster sampled inference for sleep and CH scoring. It does not simply call `integrated_score` for every node in every round. The 100-interval centroid is a documented numerical approximation. `choose_fuzzy_heads` selects the highest-ranked K eligible candidates; it does not interpret Z as a Bernoulli probability. The sleep policy skips `ceil(sleep multiplier)` subsequent one-second rounds after an awake round, including for cluster heads. The model has no buffering.

## Experiment workflow

`experiments/monte_carlo.py`: `execute` schedules runs; `run_one` invokes the baseline or fuzzy `simulate`; `summary_table`, `paired_table` and `curve_summary` generate aggregate data. Each completed run is checkpointed and tied to a manifest.

`experiments/analyze_results.py`: `load` validates the experiment manifest, checkpoint presence, matched seeds, energy balance and curve endpoints; `analyze` computes descriptive metrics and generates eight plots.

`experiments/paired_significance.py`: `analyze` constructs within-seed paired differences and runs paired inference; `holm` adjusts the p-values within each analysis family. The `--sleep-contrast` argument compares the two fuzzy variants directly.

`app.py`: the local HTTP server exposes the laboratory, a short live simulation and the archived results. The web interface is a presentation layer over the existing Python calculations; it is not a separate scientific model. The saved-results tab reads files in `results/monte_carlo/`.

## Questions to be ready to answer

1. What is fuzzified and what is defuzzified? Show an actual input's memberships, active rules and centroid.
2. Why is fuzzy ranking different from a probability? Explain K and epoch eligibility.
3. Why did sleep improve survival without preserving data collection? Explain the two delivery denominators and the missing readings.
4. Which parameters come from the article and which were reconstructed? Consult the [model audit](model_audit.md).
5. What does a censored FND mean? Explain the 5,000-round observation limit and restricted time.
6. Why use matched seeds and multiple-comparison correction? Explain reproducibility, paired differences and exploratory inference.
