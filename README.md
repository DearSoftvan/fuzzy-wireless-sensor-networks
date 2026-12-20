# Fuzzy Wireless Sensor Networks

**Independent reimplementation and experimental evaluation of fuzzy logic-based cluster head selection in mobile wireless sensor networks**

Safvan ÖZTÜRK · Fuzzy Logic graduate course project · Sakarya University · December 2026

This Python project reconstructs a published fuzzy cluster-head selection framework and compares its network survival, radio energy consumption and sensing service against a classical LEACH baseline. It is an independent implementation, not an exact replication of the original MATLAB experiments.

## Methods

| Mode | Cluster-head election | Actual sleep scheduling |
|---|---|---|
| `leach` | Classical probabilistic LEACH rotation | No |
| `fuzzy_leach` | LEACH-based candidate count, fuzzy ranking | No |
| `fuzzy_sleep` | Same fuzzy ranking among awake eligible nodes | Yes |

The three Mamdani controllers use MIN implication, MAX aggregation and centroid defuzzification: mobility (9 rules), sleep duration (9 rules) and cluster-head suitability (27 rules). The radio model accounts for transmission, reception and data aggregation. All methods share the initial deployment, external mobility inputs and energy model for each matched seed.

## Quick start (macOS/Linux)

From the repository root, using Python 3:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 app.py --test
python3 app.py
```

Open <http://127.0.0.1:8000> in your browser. Stop the server with Ctrl+C. If port 8000 is occupied, use `python3 app.py --port 8001` instead. The controllers, network simulations and web server use the Python standard library; Matplotlib, NumPy, pandas and SciPy are needed for the analysis scripts. The virtual environment is not versioned.

The browser provides a fuzzy laboratory (including membership degrees, rule activation and centroid results), short live network simulations (up to 100 nodes and 500 rounds), and saved Monte Carlo results. The saved results section reads the existing `results/monte_carlo/` summaries and analysis files; viewing them does not require rerunning the experiments. Full experiments are run from the command line.

## Validation and demonstration

```bash
python3 controllers/mobility_controller.py --test
python3 controllers/sleeping_controller.py --test
python3 controllers/cluster_head_controller.py --test
python3 simulation/energy_model.py --test
python3 simulation/leach_simulation.py --test
python3 simulation/fuzzy_leach_simulation.py --test
python3 experiments/monte_carlo.py --test
python3 app.py --test
```

The first seven commands account for 317 reported checks/test scenarios (41 + 62 + 163 + 16 + 16 + 11 + 8), verified locally during development. The application self-test is additional. These checks validate implementation behavior, not the external validity of the scientific model.

Three independent worked examples:

```bash
python3 controllers/mobility_controller.py --speed 7.5 --pause 10
python3 controllers/sleeping_controller.py --throughput 100 --battery 125
python3 controllers/cluster_head_controller.py --energy 0.5 --sleeping 37.5 --mobility 0.5
```

Expected centroids: 0.80555556, 29.31818192 (sleep multiplier; approximately 29.318 s for a 1 s sampling period), and 0.62500000 respectively. The integrated example is:

```bash
python3 controllers/cluster_head_controller.py --integrated \
  --energy 0.5 --throughput 100 --speed 5 --pause 10
```

Expected outputs: sleep multiplier 25, mobility 0.5, CH score 0.5. A CH score is a ranking criterion, not a calibrated selection probability.

## Experimental results

50 matched seeds per method (42, 45, ..., 189); 150 simulations in total. Each simulation starts with 100 nodes in a 100 m × 100 m area, 1 J/node, a central base station, 4,000-bit packets, p = 0.05, a 5,000-round observation horizon and 100 numerical centroid intervals in the fuzzy network simulation.

| Mean metric | LEACH | Fuzzy LEACH | Fuzzy + Sleep |
|---|---:|---:|---:|
| First node death (round) | 2057.22 | 2032.44 | Not observed |
| Half node death (round) | 2262.44 | 2260.10 | Not observed |
| Last node death (round) | 2502.26 | 2480.08 | Not observed |
| Alive nodes at horizon | 0 | 0 | 100 |
| Consumed radio energy (J) | 100.00 | 100.00 | 19.46 |
| Fixed-horizon demand coverage (%) | 45.04 | 44.97 | 9.77 |
| Energy per delivered reading (mJ) | 0.4441 | 0.4447 | 0.3982 |

Source: the project’s `results/monte_carlo/analysis/report_metrics.csv`. No sleep-mode death events were observed in the 5,000-round horizon. The actual lifetime is therefore unknown beyond that boundary.

Fuzzy ranking alone does not demonstrate a lifetime advantage in this model. Adding the sleep policy improves observed survival and reduces radio energy per delivered reading, but delivers approximately 78.3% fewer readings than classical LEACH. The 100% active delivery ratio is conditional on awake readings and is **not** 100% demand coverage.

## Reproduce the experiments

See [Reproducibility guide](documents/reproducibility.md) for single-seed runs, a small smoke test, full Monte Carlo execution, graph generation, paired t-tests, Wilcoxon tests and Holm corrections. The original results should be preserved; use a fresh output directory for new configurations or source versions. Full graph regeneration requires the individual run checkpoints, not just the committed summary CSVs.

## Repository layout

```text
controllers/      Three fuzzy inference controllers
simulation/       Energy model, LEACH and fuzzy LEACH
experiments/      Monte Carlo runner and statistical analysis
results/          Single-seed results, Monte Carlo summaries and figures
documents/       Academic report, LaTeX sources, model audit and guides
app.py            Local web laboratory
requirements.txt  Analysis dependencies
```

- [Academic report (PDF)](documents/fuzzy_wsn_academic_report.pdf)
- [LaTeX source](documents/latex/main.tex)
- [Model audit and limitations](documents/model_audit.md)
- [Code map and call paths](documents/code_map.md)
- [Reproducibility guide](documents/reproducibility.md)

## Scientific scope and limitations

Published membership parameters and rules are retained where available. Missing sleep rule consequents, CH output sets, battery mapping, ranking integration and other unspecified settings are documented reconstruction choices. Mamdani/centroid follows the article's architecture despite conflicting Sugeno wording. Links are ideal; idle, sensing, control, movement and sleep energy costs, buffering and explicit mobility-induced link failures are not modeled. Laboratory controllers use 10,000 centroid intervals while the network experiments use 100. The sleep-only classical LEACH arm is absent, so the experiment cannot establish a fuzzy/sleep interaction. Statistical tests are exploratory and confidence intervals are unadjusted. The article-level Web of Science accession is not yet verified.

## Reference and attribution

Zaidi, M. M., & Bouazzi, I. R. (2026). *An Efficient Fuzzy Logic Controller for Enhancing the Lifetime of Mobile WSNs Through Smart Cluster Head Selection Using Sleeping Time and Mobility Factor*. International Journal of Distributed Sensor Networks. [doi:10.1155/dsn/9944557](https://doi.org/10.1155/dsn/9944557).

Heinzelman, W. B., Chandrakasan, A. P., & Balakrishnan, H. (2002). *An Application-Specific Protocol Architecture for Wireless Microsensor Networks*. IEEE Transactions on Wireless Communications, 1(4), 660–670. [doi:10.1109/TWC.2002.804190](https://doi.org/10.1109/TWC.2002.804190).

Course-project implementation and independently generated simulation data: Safvan ÖZTÜRK (2026). The source article is not redistributed by this documentation package. No software license is asserted by this README.
