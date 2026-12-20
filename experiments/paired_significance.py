"""Exploratory paired analysis of Monte Carlo per_run.csv.
Requires pandas, numpy, scipy. Run from project root:
python3 experiments/paired_significance.py --input results/monte_carlo/per_run.csv --output results/monte_carlo/analysis/paired_significance_results.csv
"""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

METRICS = {
    "FND_restricted": (1, "rounds"),
    "HND_restricted": (1, "rounds"),
    "LND_restricted": (1, "rounds"),
    "fixed_horizon_delivery_ratio": (100, "percentage points"),
    "joules_per_reading": (1000, "mJ/reading"),
    "consumed_j": (1, "J"),
    "active_delivery_ratio": (100, "percentage points"),
}
MODES = ["leach", "fuzzy_leach", "fuzzy_sleep"]

def holm(p):
    valid = p.dropna().sort_values()
    adjusted = np.minimum(1, np.maximum.accumulate(
        valid.to_numpy() * np.arange(len(valid), 0, -1)))
    return pd.Series(adjusted, index=valid.index).reindex(p.index)

def analyze(data, reference="leach", comparison_modes=None):
    if set(data["mode"]) != set(MODES) or data.duplicated(["mode", "seed"]).any():
        raise ValueError("Expected three modes and unique mode/seed pairs.")
    seeds = set(data.loc[data["mode"] == "leach", "seed"])
    if len(seeds) != 50 or any(set(data.loc[data["mode"] == m, "seed"]) != seeds for m in MODES):
        raise ValueError("Expected 50 matched seeds per mode.")
    if reference not in MODES: raise ValueError("Unknown reference")
    if comparison_modes is None:
        comparison_modes = [m for m in MODES if m != reference]
    if any(m not in MODES or m == reference for m in comparison_modes):
        raise ValueError("Invalid comparison mode")
    rows = []
    for mode in comparison_modes:
        for metric, (scale, unit) in METRICS.items():
            wide = data.pivot(index="seed", columns="mode", values=metric)
            x = (wide[mode] - wide[reference]) * scale
            if not np.isfinite(x).all():
                raise ValueError(f"Missing/nonfinite values: {metric}")
            n = len(x)
            mean, sd = x.mean(), x.std(ddof=1)
            low = high = t = pval = w = np.nan
            if sd > 0:
                low, high = stats.t.interval(.95, n-1, loc=mean, scale=sd/np.sqrt(n))
                t, pval = stats.ttest_1samp(x, 0)
                w = stats.wilcoxon(x, zero_method="wilcox", alternative="two-sided").pvalue
            rows.append(dict(mode=mode, metric=metric, n=n, mean_difference=mean,
                sd_difference=sd, ci95_low=low, ci95_high=high, t=t, p=pval, wilcoxon_p=w, unit=unit))
    result = pd.DataFrame(rows)
    result["p_holm"] = holm(result["p"])
    result["wilcoxon_p_holm"] = holm(result["wilcoxon_p"])
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--sleep-contrast", action="store_true", help="Separate exploratory family: fuzzy_sleep minus fuzzy_leach")
    args = parser.parse_args()
    result = analyze(pd.read_csv(args.input), "fuzzy_leach" if args.sleep_contrast else "leach", ["fuzzy_sleep"] if args.sleep_contrast else None)
    if args.sleep_contrast:
        result.insert(1, "reference", "fuzzy_leach")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False)
    print(result.to_string(index=False))
    print(f"COMPLETE: {len(result)} comparisons; {result.p.notna().sum()} testable | {args.output}")
