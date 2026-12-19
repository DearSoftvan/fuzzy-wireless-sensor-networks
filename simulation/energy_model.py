"""First-order radio energy model for mobile WSN simulation.

Parameters: Zaidi and Bouazzi (2026), section 5.1,
https://doi.org/10.1155/dsn/9944557.
Equations: standard LEACH first-order radio model (Heinzelman et al., 2002).
All energies are in joules, distances in metres and packet lengths in bits.
Perfect aggregation into one outgoing packet is an explicit modelling assumption.
Idle, sleep, sensing and control overhead are not included in this radio model.
"""
import argparse
import math
import unittest

E_ELEC = 50e-9
EPS_FS = 10e-12
EPS_MP = 0.0013e-12
E_DA = 5e-9
PACKET_BITS = 4000
INITIAL_ENERGY = 1.0
D0 = math.sqrt(EPS_FS / EPS_MP)


def _nonnegative(value, name):
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be finite and nonnegative")
    return value


def _count(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer")
    return value


def tx_energy(bits, distance):
    """Energy to transmit bits across distance (J)."""
    _count(bits, 'bits')
    _nonnegative(distance, 'distance')
    amplifier = EPS_FS * distance**2 if distance < D0 else EPS_MP * distance**4
    return bits * (E_ELEC + amplifier)


def rx_energy(bits):
    """Energy to receive bits (J)."""
    return _count(bits, 'bits') * E_ELEC


def aggregation_energy(bits, signals=1):
    """Energy to aggregate signals of equal length (J)."""
    return _count(bits, 'bits') * _count(signals, 'signals') * E_DA


def cluster_head_energy(member_count, distance_to_bs, bits=PACKET_BITS):
    """CH receives member_count packets, aggregates them and its own,
    then transmits one packet of length bits to the BS (perfect aggregation).
    """
    _count(member_count, 'member_count')
    return (member_count * rx_energy(bits)
            + aggregation_energy(bits, member_count + 1)
            + tx_energy(bits, distance_to_bs))


def remaining_energy(current, cost):
    """Remaining energy after a debit, clamped at zero.
    The network simulator must separately check affordability BEFORE counting
    any operation as successful. This helper alone does not imply delivery.
    """
    _nonnegative(current, 'current energy')
    _nonnegative(cost, 'energy cost')
    return max(0.0, current - cost)


class EnergyTests(unittest.TestCase):
    def test_threshold(self):
        self.assertAlmostEqual(D0, 87.7058019307, places=8)

    def test_tx_zero_distance(self):
        self.assertAlmostEqual(tx_energy(4000, 0), 0.0002, places=12)

    def test_tx_free_space(self):
        self.assertAlmostEqual(tx_energy(4000, 20), 0.000216, places=12)

    def test_tx_multipath(self):
        self.assertAlmostEqual(tx_energy(4000, 100), 0.00072, places=12)

    def test_threshold_continuity(self):
        self.assertAlmostEqual(EPS_FS * D0**2, EPS_MP * D0**4, places=18)
        self.assertAlmostEqual(tx_energy(4000, D0), tx_energy(4000, D0-1e-8), places=12)

    def test_rx(self):
        self.assertAlmostEqual(rx_energy(4000), 0.0002, places=12)

    def test_aggregation(self):
        self.assertAlmostEqual(aggregation_energy(4000, 5), 0.0001, places=12)

    def test_cluster_head(self):
        self.assertAlmostEqual(cluster_head_energy(4, 50), 0.0012, places=12)

    def test_cluster_head_no_members(self):
        self.assertAlmostEqual(cluster_head_energy(0, 50), 0.00032, places=12)

    def test_zero_bits(self):
        self.assertEqual(tx_energy(0, 20), 0)
        self.assertEqual(rx_energy(0), 0)
        self.assertEqual(aggregation_energy(0, 5), 0)

    def test_remaining(self):
        self.assertAlmostEqual(remaining_energy(1, 0.000216), 0.999784, places=12)

    def test_depleted(self):
        self.assertEqual(remaining_energy(0.0001, 0.0002), 0)
        self.assertEqual(remaining_energy(0.0002, 0.0002), 0)

    def test_increasing_distance(self):
        costs = [tx_energy(4000, d) for d in range(201)]
        self.assertTrue(all(a < b for a, b in zip(costs, costs[1:])))

    def test_bad_distance(self):
        for d in (-1, math.inf, math.nan):
            with self.subTest(d=d), self.assertRaises(ValueError):
                tx_energy(4000, d)

    def test_bad_counts(self):
        for bits in (-1, 2.5, True):
            with self.subTest(bits=bits), self.assertRaises(ValueError):
                rx_energy(bits)
        with self.assertRaises(ValueError):
            cluster_head_energy(-1, 20)
        with self.assertRaises(ValueError):
            aggregation_energy(4000, -1)

    def test_bad_energy(self):
        with self.assertRaises(ValueError):
            remaining_energy(-1, 0)
        with self.assertRaises(ValueError):
            remaining_energy(1, -1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--test', action='store_true')
    parser.add_argument('--bits', type=int, default=PACKET_BITS)
    parser.add_argument('--distance', type=float, default=20.0)
    parser.add_argument('--members', type=int, default=4)
    parser.add_argument('--bs-distance', type=float, default=50.0)
    parser.add_argument('--energy', type=float, default=INITIAL_ENERGY)
    args = parser.parse_args()
    if args.test:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(EnergyTests)
        result = unittest.TextTestRunner(verbosity=1).run(suite)
        if not result.wasSuccessful():
            raise SystemExit(1)
    try:
        tx = tx_energy(args.bits, args.distance)
        rx = rx_energy(args.bits)
        da = aggregation_energy(args.bits, args.members + 1)
        ch = cluster_head_energy(args.members, args.bs_distance, args.bits)
        remaining = remaining_energy(args.energy, tx)
        ch_remaining = remaining_energy(args.energy, ch)
    except ValueError as exc:
        parser.error(str(exc))
    print(f'Threshold distance d0 = {D0:.6f} m')
    print(f'Packet size: {args.bits} bits')
    regime = 'free space (d^2)' if args.distance < D0 else 'multipath (d^4)'
    print(f'TX at {args.distance:g} m [{regime}] = {tx:.9f} J')
    print(f'RX = {rx:.9f} J')
    print(f'CH aggregation ({args.members+1} signals) = {da:.9f} J')
    print(f'CH total ({args.members} members, BS distance {args.bs_distance:g} m) = {ch:.9f} J')
    print(f'Member remaining energy = {remaining:.9f} J')
    print(f'CH remaining energy = {ch_remaining:.9f} J')


if __name__ == '__main__':
    main()
