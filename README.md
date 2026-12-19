# Fuzzy Wireless Sensor Networks

An independent reimplementation of a fuzzy logic-based
cluster head selection mechanism for mobile wireless
sensor networks.

## Implemented Controllers

- Mobility Factor Controller (9 rules)
- Sleeping Time Controller (9 rules)
- Cluster Head Selection Controller (27 rules)

All controllers use Mamdani inference and centroid
defuzzification.

## Validation

- Mobility Controller: 41 tests passed
- Sleeping Controller: 62 tests passed
- Cluster Head Controller: 163 tests passed

## Reference Paper

Zaidi, M. M., and Bouazzi, I. R. (2026).
An Efficient Fuzzy Logic Controller for Enhancing the
Lifetime of Mobile WSNs Through Smart Cluster Head
Selection Using Sleeping Time and Mobility Factor.

DOI: https://doi.org/10.1155/dsn/9944557

## Development Status

Work in progress.

Missing model parameters and rules are independently
defined and documented as implementation assumptions.

Network simulation and performance evaluation are pending.
