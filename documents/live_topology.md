# Live WSN topology — visualization extension

The fourth UI version includes a **Live WSN topology** tab. Run one of the three
existing engines using chosen nodes, area, rounds, CH ratio and seed. The
server records the initial deployment and each completed round, then the browser
replays the snapshots. It does not simulate motion or choose heads in JavaScript.
No third-party packages are needed. The demo is limited to 100 nodes and 500 rounds.

## Source path

- `app.py`: `/api/topology` validates inputs and serves recorded frames.
- `simulation/topology_trace.py`: snapshots read-only copies of the actual node
  state, round metrics and communication events via optional observer callbacks.
- `simulation/leach_simulation.py`: original `simulate` and `communicate` logic
  with optional observer and attempted-hop recording.
- `simulation/fuzzy_leach_simulation.py`: same fuzzy election, sleep and mobility
  logic, with optional recording of scores actually used by the ranking function.
- `tests/test_topology_trace.py`: regression and frame invariants.

The initial frame is round 0 (no communication). Positions are captured after
movement, roles describe the start of communication in that round, and energy
and survival describe the end of that round. A dead node is colored red even if
it was a head at the start of that round. Motion continues independently of
communication sleep; even dead nodes retain the model's exogenous positions.
Wake round is the next round in which the sleep timer permits communication
(one-based). Speed is the assigned waypoint speed, not instantaneous speed
while paused. Fuzzy score is N/A if it was not evaluated in that round (e.g.,
classical LEACH, sleeping nodes, ineligible candidates or ranking not needed).

Lines show attempted single hops (member to CH, CH to BS, or direct to BS when
no CH). A successful member hop means TX and RX energy checks succeeded, not
necessarily successful end-to-end delivery. A failed red hop indicates an
energy-limited attempt, not an RF collision. The model still uses ideal links,
perfect aggregation, zero sleep energy and no explicit MAC/PHY or interference.

## Verification

From the project root:

```sh
python3 simulation/leach_simulation.py --test
python3 simulation/fuzzy_leach_simulation.py --test
python3 tests/test_topology_trace.py --reference
python3 app.py --test
python3 app.py
```

The optional `--reference` check runs the original three 100-node seed-42
experiments at the 5000-round horizon with trace callbacks enabled, and compares
all numeric fields against the three saved CSVs in `results/` (including initial
round 0). Do not delete or overwrite these CSVs before testing. Seven new test
cases verify unchanged rows, shared mobility, energy/role/link invariants,
sleep states, actual ranking scores, failed hops and static deployment.

Development validation: 16 LEACH + 11 fuzzy tests passed, all 7 new trace tests
passed; seed-42 CSV matches: 2469 LEACH rows, 2447 fuzzy rows, 5001 sleep rows.
HTTP endpoint tested separately; offline Chromium interaction tested using actual
Python JSON fixtures. Browser access to the local HTTP URL was restricted in
the development environment, so end-to-end live browser acceptance remains a
local check. This is not a claim that all 150 runs were repeated.

## Historical Monte Carlo results

The patch changes the source file hashes of both engines even though the default
algorithm and seed-42 results are unchanged. Keep the existing 150-run manifest,
CSV files and figures intact; they belong to the historical experiment version.
`monte_carlo.py` will correctly reject resuming an old output directory after
this patch. To reproduce the historical manifest exactly, use the commit before
this update (see git history) in a separate checkout. For new runs with the
instrumented version choose a new output directory, e.g.
`--output results/monte_carlo_topology_v2`. Do not alter the original manifest.
