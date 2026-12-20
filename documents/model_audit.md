# Model audit (2026-12-20)

Scope: independent reimplementation of Zaidi & Bouazzi (2026), DOI 10.1155/dsn/9944557. Article-level Web of Science accession remains unverified. The review used the supplied article PDF, delivered source files and uploaded 150-run CSV, not a fresh inspection of the remote repository.

## Corrections
- UI accepts both decimal commas and points, validates numeric ranges on the server, ignores disabled independent inputs in integrated mode, and displays undefined confidence intervals as N/A. Backend self-test and JavaScript syntax check passed. Browser retest is required.
- Original paired inference output reproduced byte-for-byte before the additive change. A new `--sleep-contrast` option directly compares fuzzy_sleep against fuzzy_leach. Seven exploratory contrasts use a separate Holm correction family; original 13-test family is unchanged. The new comparison must not be interpreted as a complete factorial ablation or evidence of synergy.
- Do not equate improved survival with preserved data collection. The fixed-horizon coverage denominator is initial nodes times horizon, whereas active delivery is conditional on awake readings. The latter is 100% under ideal links for the sleep mode; it is not 100% workload coverage.
- The paper reports inconsistent survival/lifetime summaries (pp. 12–14, Figs. 9–11); do not calibrate our code to those reported values. LEACH [29] is a reference curve from another study, not a controlled reproduction of our baseline.

## Independent implementation choices
- Article Table 1 membership parameters, nine mobility rules and Table 3's 27 CH rules retained. Residual-energy triangle vertices read from Fig. 2; pause time axis interpreted linearly despite inconsistent labels in Fig. 6. Sleep rule consequents and five CH output membership functions independently specified. Mamdani/centroid follows Fig. 7 despite conflicting Sugeno statement in text. The 0–512 battery scale is logical, not an 8-bit ADC (0–255). CH output is a ranking score, not a calibrated probability.
- Same initial deployment and exogenous movement trajectory per matched seed; election draws depend on eligibility and may diverge across protocols. LEACH epoch rotation, ranking, p=.05, one-second time step, battery mapping, and prior active-round network-level delivery ratio proxy are implementation choices. Th/WL high set is not activated by the simulated ratio (0–100%); standalone controller supports the paper's 0–200 universe.
- Ideal links, no sensing/idle/sleep/control/movement energy, no buffering, perfect aggregation, direct BS fallback when no CH. Mobility affects positions/score but no explicit link break or reclustering cost. Results apply only to this model.

## Numerical sensitivity
The Monte Carlo model explicitly uses a 100-interval numerical centroid, while laboratory calculations use 10,000. Ceil of an approximate sleep multiplier may differ from ceil of its analytic value. Example E=.05, Th/WL=100: analytic sleep multiplier=43; 100-interval estimate=43.0033333, yielding 44 skipped rounds. This is a numerical limitation, not a claim of exact scheduling. Keep original runs intact; a future exact-centroid scheduling variant must use a separate experiment version/directory and regenerate affected results.

Seed 42, fuzzy_sleep, 100 nodes, 5000 rounds, p=.05: 100 intervals -> 48,889 delivered, 80.524461341 J residual, 100 alive; 200 intervals -> 48,853 delivered, 80.545143824 J residual, 100 alive. No death observed at either resolution. This is a single-seed sensitivity check, not proof of convergence across all seeds. No original simulation code is changed by this patch.

## Interpretation
Fuzzy ranking alone did not improve mean FND relative to LEACH; HND/LND conclusions are test-sensitive. Fuzzy + Sleep improves survival over the 5000-round horizon and lowers radio energy per delivered reading, but sacrifices coverage. The direct sleep contrast isolates adding the sleep policy to this fuzzy implementation; a sleep-only classical LEACH comparator with matched workload would be required to test the interaction between sleep scheduling and fuzzy ranking. No real hardware results or exact replication claimed. All significance analyses are exploratory; confidence intervals are unadjusted and restricted lifetime times are not observed death times when censored.
