"""EXP-05: classical LEACH baseline (independent round-based simulation).
Run beside energy_model.py. Standard library only.
Paper: Zaidi & Bouazzi (2026), DOI 10.1155/dsn/9944557.
Assumptions: p=.05, one packet per live node per round, perfect aggregation,
ideal links, no idle/sensing/control/movement costs, direct BS fallback when
no CH is elected. Optional Random Waypoint: 1 s/round, uniform speeds 1–10 m/s
and pauses 0–20 s. No fuzzy scheduling in this baseline.
"""
import argparse
import csv
import math
import random
import unittest
from dataclasses import dataclass
from pathlib import Path
from energy_model import (INITIAL_ENERGY, PACKET_BITS, tx_energy, rx_energy,
                          aggregation_energy, remaining_energy)

@dataclass
class Node:
    id: int
    x: float
    y: float
    energy: float = INITIAL_ENERGY
    last_ch_epoch: int = -1
    target: tuple = (0., 0.)
    speed: float = 1.
    pause: float = 0.
    pause_left: float = 0.

    @property
    def alive(self):
        return self.energy > 0

    def debit(self, cost):
        """A failed operation consumes the remaining energy, delivers nothing."""
        ok = self.energy >= cost and self.alive
        self.energy = remaining_energy(self.energy, cost)
        return ok


def distance(a, b):
    return math.hypot(a[0]-b[0], a[1]-b[1])


def threshold(p, round_index):
    if not 0 < p <= 1 or not math.isclose(1/p, round(1/p)) or round_index < 0:
        raise ValueError('p must be reciprocal of a positive integer; round >= 0')
    epoch = round(1/p)
    return 1/(epoch - round_index % epoch)


def choose_heads(nodes, p, r, rng):
    epoch = r // round(1/p)
    t = threshold(p, r)
    heads = []
    for n in nodes:
        if n.alive and n.last_ch_epoch != epoch and rng.random() < t:
            n.last_ch_epoch = epoch
            heads.append(n)
    return heads


def deploy(count, side, rng):
    return [Node(i, rng.uniform(0, side), rng.uniform(0, side)) for i in range(count)]


def new_waypoint(n, side, rng):
    n.target = (rng.uniform(0, side), rng.uniform(0, side))
    n.speed = rng.uniform(1, 10)
    n.pause = rng.uniform(0, 20)


def move(n, side, rng, dt=1.):
    """Consume dt seconds of travel/pause, preserving state between rounds."""
    while dt > 1e-12:
        if n.pause_left > 0:
            elapsed = min(dt, n.pause_left)
            n.pause_left -= elapsed
            dt -= elapsed
            if n.pause_left <= 1e-12:
                new_waypoint(n, side, rng)
            continue
        d = distance((n.x, n.y), n.target)
        travel = d/n.speed
        if travel > dt:
            f = dt/travel
            n.x += (n.target[0]-n.x)*f
            n.y += (n.target[1]-n.y)*f
            break
        n.x, n.y = n.target
        dt -= travel
        n.pause_left = n.pause
        if n.pause_left <= 1e-12:
            new_waypoint(n, side, rng)


def communicate(nodes, heads, bs, bits=PACKET_BITS, *, events=None):
    """Return offered readings, BS packets, and source readings delivered.
    Sequential RX then aggregation and TX; no data credited if final TX fails.
    Each live node offers one reading. CH includes its own reading.
    """
    live = [n for n in nodes if n.alive]
    offered = len(live)
    head_ids = {h.id for h in heads}
    packets = readings = 0
    if not heads:
        for n in live:
            ok = n.debit(tx_energy(bits, distance((n.x,n.y), bs)))
            if events is not None:
                events.append((n.id, None, ok))
            if ok:
                packets += 1
                readings += 1
        return offered, packets, readings
    members = {h.id: [] for h in heads}
    for n in live:
        if n.id not in head_ids:
            h = min(heads, key=lambda h: (distance((n.x,n.y),(h.x,h.y)), h.id))
            members[h.id].append(n)
    for h in heads:
        received = 0
        for n in members[h.id]:
            if not h.alive:
                break  # no remaining receiver; no additional TX attempted
            ok = n.debit(tx_energy(bits, distance((n.x,n.y),(h.x,h.y))))
            if ok:
                ok = h.debit(rx_energy(bits))
                if ok:
                    received += 1
            if events is not None:
                events.append((n.id, h.id, ok))
        if h.alive and h.debit(aggregation_energy(bits, received+1)):
            ok = h.debit(tx_energy(bits, distance((h.x,h.y),bs)))
            if events is not None:
                events.append((h.id, None, ok))
            if ok:
                packets += 1
                readings += received+1
    return offered, packets, readings


def simulate(count=100, side=100., rounds=5000, p=.05, seed=42, mobile=True, *, observer=None):
    if count < 1 or rounds < 1 or not math.isfinite(side) or side <= 0:
        raise ValueError('nodes, rounds, and area side must be positive')
    threshold(p,0)
    deployment_rng = random.Random(seed)
    election_rng = random.Random(seed+1)
    mobility_rng = random.Random(seed+2)
    nodes = deploy(count, side, deployment_rng)
    bs = (side/2, side/2)
    for n in nodes:
        new_waypoint(n, side, mobility_rng)
    rows = [dict(round=0, alive=count, dead=0, residual_j=float(count), consumed_j=0.,
                 heads=0, offered=0, bs_packets=0, delivered=0)]
    if observer is not None:
        observer(rows[0], nodes, [], [], [], None, {}, {}, None, None)
    for r in range(rounds):
        if not any(n.alive for n in nodes):
            break
        if mobile:
            # Advance even dead nodes to keep exogenous mobility RNG independent
            # of energy-dependent survival in future protocol comparisons.
            for n in nodes:
                move(n, side, mobility_rng)
        heads = choose_heads(nodes, p, r, election_rng)
        events = [] if observer is not None else None
        before = {n.id: n.energy for n in nodes} if observer is not None else None
        active = [n.id for n in nodes if n.alive] if observer is not None else None
        offered, packets, delivered = communicate(nodes, heads, bs, events=events)
        alive = sum(n.alive for n in nodes)
        residual = math.fsum(n.energy for n in nodes)
        rows.append(dict(round=r+1, alive=alive, dead=count-alive, residual_j=residual,
                         consumed_j=count-residual, heads=len(heads), offered=offered,
                         bs_packets=packets, delivered=delivered))
        if observer is not None:
            observer(rows[-1], nodes, active, heads, events, before, {}, {}, None, None)
    return rows


def summarize(rows):
    count = rows[0]['alive']
    def event(limit):
        return next((r['round'] for r in rows if r['dead'] >= limit), None)
    offered = sum(r['offered'] for r in rows)
    delivered = sum(r['delivered'] for r in rows)
    return dict(FND=event(1), HND=event(math.ceil(count/2)), LND=event(count),
                rounds=rows[-1]['round'], alive=rows[-1]['alive'],
                residual_j=rows[-1]['residual_j'], consumed_j=rows[-1]['consumed_j'],
                offered=offered, delivered=delivered,
                bs_packets=sum(r['bs_packets'] for r in rows),
                delivery_ratio=delivered/offered if offered else None,
                joules_per_reading=rows[-1]['consumed_j']/delivered if delivered else None)


def write_csv(rows, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


class BaselineTests(unittest.TestCase):
    def test_threshold(self):
        self.assertAlmostEqual(threshold(.05,0),.05)
        self.assertAlmostEqual(threshold(.05,10),.1)
        self.assertEqual(threshold(.05,19),1)
    def test_epoch_rotation(self):
        ns=deploy(100,100,random.Random(42)); rng=random.Random(7)
        elected=[n.id for r in range(20) for n in choose_heads(ns,.05,r,rng)]
        self.assertEqual(sorted(elected), list(range(100)))
    def test_dead_excluded(self):
        n=Node(0,0,0,0); self.assertEqual(choose_heads([n],.05,19,random.Random(1)),[])
    def test_debit(self):
        n=Node(0,0,0,.0001); self.assertFalse(n.debit(.0002)); self.assertEqual(n.energy,0)
    def test_exact_energy(self):
        n=Node(0,0,0,.0002); self.assertTrue(n.debit(.0002)); self.assertFalse(n.alive)
    def test_direct(self):
        n=Node(0,20,0); self.assertEqual(communicate([n],[],(0,0)),(1,1,1)); self.assertAlmostEqual(n.energy,.999784)
    def test_cluster(self):
        h=Node(0,50,0); ns=[h]+[Node(i,70,0) for i in range(1,5)]
        self.assertEqual(communicate(ns,[h],(0,0)),(5,1,5)); self.assertAlmostEqual(h.energy,.9988)
        for n in ns[1:]: self.assertAlmostEqual(n.energy,.999784)
    def test_failed_rx(self):
        h=Node(0,0,0,.0001); n=Node(1,0,0)
        self.assertEqual(communicate([h,n],[h],(0,0)),(2,0,0)); self.assertEqual(h.energy,0)
    def test_failed_tx(self):
        h=Node(0,0,0,.00021); n=Node(1,0,0)
        self.assertEqual(communicate([h,n],[h],(0,0)),(2,0,0))
    def test_nearest(self):
        a=Node(0,0,0); b=Node(1,100,0); n=Node(2,90,0)
        communicate([a,b,n],[a,b],(50,0)); self.assertAlmostEqual(n.energy,1-tx_energy(4000,10))
        self.assertAlmostEqual(a.energy-b.energy,rx_energy(4000)+aggregation_energy(4000))
    def test_movement_bounds(self):
        rng=random.Random(11); n=deploy(1,100,rng)[0]; new_waypoint(n,100,rng)
        for _ in range(1000):
            move(n,100,rng); self.assertTrue(0<=n.x<=100 and 0<=n.y<=100)
    def test_pause(self):
        n=Node(0,10,10,target=(10,10),speed=2,pause=5,pause_left=3)
        move(n,100,random.Random(1)); self.assertEqual((n.x,n.y,n.pause_left),(10,10,2))
    def test_repeatability(self):
        self.assertEqual(simulate(20,rounds=40),simulate(20,rounds=40))
    def test_invariants(self):
        rows=simulate(25,rounds=500)
        for a,b in zip(rows,rows[1:]):
            self.assertGreaterEqual(a['alive'],b['alive']); self.assertGreaterEqual(a['residual_j']+1e-12,b['residual_j'])
            self.assertAlmostEqual(b['residual_j']+b['consumed_j'],25)
            self.assertEqual(b['alive']+b['dead'],25); self.assertLessEqual(b['delivered'],b['offered'])
    def test_censoring(self):
        s=summarize(simulate(10,rounds=1)); self.assertIsNone(s['FND']); self.assertIsNone(s['LND'])
    def test_event_rounds(self):
        rows=simulate(12,rounds=5000, mobile=False); s=summarize(rows)
        self.assertIsNotNone(s['FND']); self.assertIsNotNone(s['LND']); self.assertLessEqual(s['FND'],s['HND']); self.assertLessEqual(s['HND'],s['LND']); self.assertEqual(s['alive'],0)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--test',action='store_true'); p.add_argument('--nodes',type=int,default=100)
    p.add_argument('--area',type=float,default=100); p.add_argument('--rounds',type=int,default=5000)
    p.add_argument('--p',type=float,default=.05); p.add_argument('--seed',type=int,default=42)
    p.add_argument('--static',action='store_true'); p.add_argument('--output',default='results/leach_seed42.csv')
    a=p.parse_args()
    if a.test:
        result=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(BaselineTests))
        raise SystemExit(0 if result.wasSuccessful() else 1)
    try: rows=simulate(a.nodes,a.area,a.rounds,a.p,a.seed,not a.static)
    except ValueError as e: p.error(str(e))
    write_csv(rows,a.output)
    print(f'LEACH | nodes={a.nodes} | area={a.area:g} m | p={a.p:g} | seed={a.seed} | mobile={not a.static}')
    for key,value in summarize(rows).items():
        print(f'{key}: {"not reached" if value is None else format(value,".9f") if isinstance(value,float) else value}')
    print(f'CSV: {a.output}')

if __name__=='__main__': main()
