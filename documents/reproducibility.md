# Reproducibility guide

Run all commands from the repository root, with the virtual environment active. See the [README](../README.md) for setup and the [model audit](model_audit.md) for scientific assumptions. These instructions describe the delivered scripts, including the audit-patched `paired_significance.py`.

## 1. Single-seed reference runs

Use a separate directory to preserve the original seed-42 evidence.

```bash
mkdir -p results/recheck
python3 simulation/leach_simulation.py --nodes 100 --area 100 --rounds 5000 --p 0.05 --seed 42 --output results/recheck/leach_seed42.csv
python3 simulation/fuzzy_leach_simulation.py --nodes 100 --area 100 --rounds 5000 --p 0.05 --seed 42 --steps 100 --output results/recheck/fuzzy_leach_seed42.csv
python3 simulation/fuzzy_leach_simulation.py --nodes 100 --area 100 --rounds 5000 --p 0.05 --seed 42 --steps 100 --sleep --output results/recheck/fuzzy_sleep_seed42.csv
```

Expected results for the delivered implementation:

| Metric | LEACH | Fuzzy LEACH | Fuzzy + Sleep |
|---|---:|---:|---:|
| FND | 1993 | 2071 | Not observed |
| HND | 2260 | 2249 | Not observed |
| LND | 2468 | 2446 | Not observed |
| Delivered readings | 225111 | 224751 | 48889 |
| Residual energy (J) | 0 | 0 | 80.524461341 |

## 2. Smoke test

```bash
python3 experiments/monte_carlo.py --nodes 20 --rounds 100 --runs 2 --workers 2 --output results/recheck/smoke
python3 experiments/analyze_results.py --input results/recheck/smoke --expected-runs 2
```

The runner must finish 6/6 simulations; the analyzer must validate six simulations and produce eight figures. Each of the two seeds has delivered counts 2000, 2000 and 260 for the three methods. The significance script is deliberately restricted to 50 paired seeds and is not intended for the smoke test.

## 3. Full reproduction

```bash
python3 experiments/monte_carlo.py \
  --nodes 100 --area 100 --rounds 5000 --p 0.05 \
  --seed-start 42 --seed-stride 3 --runs 50 --steps 100 \
  --workers 4 --output results/recheck/full
```

There are 50 matched seed triples: 42 + 3i, i = 0 through 49. Deployment uses seed, election seed+1 and mobility seed+2. The stride prevents reuse of a stream seed between repeats. External motion is matched; election draws can diverge due to eligibility. The worker count changes parallelism, not the scientific configuration.

If interrupted, repeat the same command with the same output directory. The runner requires an identical configuration, source SHA-256 hashes and Python version in the manifest; otherwise use a fresh output directory. Keep the original experiment folder intact, including raw run checkpoints. Do not resume into a directory populated by a different model version.

## 4. Statistical analysis and figures

```bash
python3 experiments/analyze_results.py --input results/recheck/full
python3 experiments/paired_significance.py \
  --input results/recheck/full/per_run.csv \
  --output results/recheck/full/analysis/paired_significance_results.csv
python3 experiments/paired_significance.py --sleep-contrast \
  --input results/recheck/full/per_run.csv \
  --output results/recheck/full/analysis/sleep_contrast_results.csv
```

The first script requires the manifest, `per_run.csv`, `curves.csv`, and all 150 CSV/JSON checkpoint pairs in `runs/`. If a clone contains only published summaries and plots, regenerate the checkpoints using the full command above. Do not delete or recreate the original manifest merely to bypass a mismatch. The two inference commands require only the complete per-run table (50 matched seeds per mode). To analyze already-published results directly, point those commands at `results/monte_carlo/per_run.csv` and choose a separate output directory if comparing against archived results.

The original analysis contains 14 contrasts (13 testable); the direct sleep contrast contains seven (all testable). These are separate exploratory Holm correction families. Paired t-test confidence intervals are ordinary, unadjusted 95% intervals; Wilcoxon is a sensitivity analysis. Constant differences produce undefined test statistics rather than spurious p-values.

## 5. Evidence inventory

| File | Purpose |
|---|---|
| `manifest.json` | Configuration, Python version, source hashes |
| `per_run.csv` | One row for each method and seed |
| `summary.csv`, `paired_differences.csv` | Runner-level descriptive statistics |
| `curves.csv` | Per-round mean and sample SD |
| `runs/*.csv`, `runs/*.json` | Individual curve and summary checkpoints |
| `analysis/report_summary.md` | Human-readable summary |
| `analysis/report_metrics.csv`, `analysis/paired_report.csv` | Descriptive results |
| `analysis/paired_significance_results.csv` | Inference against LEACH |
| `analysis/sleep_contrast_results.csv` | Additional contrast against fuzzy LEACH |
| `analysis/*.png` | Eight performance plots |

All paths are relative to the experiment output folder. In the reported study this is `results/monte_carlo/`. The local web interface uses that fixed directory for its saved-results tab. The report is based on the original experiment, not a subsequent recheck. Archive raw checkpoints separately if they are not committed. The raw data and summaries are independently generated by the project, not downloaded from the source paper.

## 6. Metric definitions

- FND/HND/LND: round at which the first, at least half, or all initial nodes are dead. An absent event has an empty raw time and observed flag 0. Restricted time is min(event time, horizon), with horizon used when no event is observed. The restricted mean is not a mean observed death time.
- `offered`: potential readings from live nodes, including suppressed sleeping readings in the sleep variant. It excludes demand from dead nodes.
- `active_readings`: readings offered by awake nodes; active delivery ratio = delivered / active readings.
- `fixed_horizon_demand`: initial node count × horizon. Coverage = delivered / fixed demand; it includes lost service from both sleep and death.
- `bs_packets`: packets received by the base station, distinct from the count of source readings delivered after aggregation.
- `joules_per_reading`: consumed modeled radio energy / delivered readings, in J; convert to mJ by multiplying by 1000.

## 7. Report compilation

From the root:

```bash
cd documents/latex
latexmk -pdf main.tex
```

Requires MacTeX/TeX Live or an equivalent LaTeX installation. Alternatively upload the LaTeX source folder as a ZIP to Overleaf, select pdfLaTeX and main.tex. Run `pdflatex main.tex` twice if latexmk is unavailable. Copy the compiled `main.pdf` to `documents/fuzzy_wsn_academic_report.pdf` when revising the report. Generated auxiliary files are not source files and need not be committed.
