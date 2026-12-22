"""EXP-06: independent fuzzy LEACH, with optional explicit sleep scheduling.
Place in simulation/ beside leach_simulation.py and energy_model.py;
existing three controllers must be in ../controllers/. Standard library only.

Election: draw the number K with the classical LEACH threshold among eligible
awake nodes, then choose the K highest fuzzy scores (ties by node id). Retain
epoch eligibility. This ranking is our reconstruction, not the paper's code.
Th/WL proxy: previous nonempty round's network delivery / attempted readings,
initial 100%. Battery = 512 * remaining/initial. Mobility uses current leg's
assigned speed and planned pause (static: 1 m/s, 20 s proxy).
Sleep mode: after each awake round, every surviving awake node (including CH)
skips ceil(sleep multiplier) subsequent 1-second rounds. No buffering;
missed readings count as offered but not delivered. Sleep costs zero in this
radio-only model; motion continues. No new hardware or channel losses added.
Numerical centroid: 100 intervals by default; configurable via --steps.
"""
import argparse
import math
import random
import sys
import unittest
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from controllers.cluster_head_controller import cluster_head_score, ENERGY, RULES as CH_RULES, OUTPUT as CH_OUTPUT, triangle
from controllers.mobility_controller import mobility_factor
from controllers.sleeping_controller import sleeping_time, TH_WL, BATTERY, RULES as SLEEP_RULES, OUTPUT as SLEEP_OUTPUT, trapezoid
from leach_simulation import (deploy, new_waypoint, move, communicate, threshold,
                              summarize, write_csv, simulate as baseline, Node)
from energy_model import INITIAL_ENERGY

@lru_cache(maxsize=32)
def output_grid(kind, steps):
    sets, fn, end = (CH_OUTPUT,triangle,1.) if kind == 'ch' else (SLEEP_OUTPUT,trapezoid,50.)
    return tuple((i*end/steps, .5 if i in (0,steps) else 1.,
                  tuple((name,fn(i*end/steps,*v)) for name,v in sets.items() if fn(i*end/steps,*v)>0))
                 for i in range(steps+1))


def sampled_centroid(kind,cuts,steps):
    # Same sampled Mamdani centroid, but precompute membership ordinates.
    area=moment=0.
    for x,w,ordinates in output_grid(kind,steps):
        mu=0.
        for name,v in ordinates:
            a=cuts.get(name,0.)
            u=a if a<v else v
            if u>mu: mu=u
        area+=w*mu
        moment+=w*mu*x
    if not area: raise ValueError('No active output area')
    return moment/area


@lru_cache(maxsize=32768)
def sleep_value(energy, ratio, steps):
    tm={k:trapezoid(ratio,*v) for k,v in TH_WL.items()}
    bm={k:trapezoid(512*energy,*v) for k,v in BATTERY.items()}
    cuts={}
    for t,b,o in SLEEP_RULES:
        a=min(tm[t],bm[b]); cuts[o]=max(cuts.get(o,0.),a)
    return sampled_centroid('sleep',cuts,steps)

@lru_cache(maxsize=32768)
def mobility_value(speed, pause, steps):
    return mobility_factor(speed, pause, steps)[0]


def fast_score(energy,sleep,mobility,steps):
    from controllers.cluster_head_controller import SLEEPING, MOBILITY
    em={k:triangle(energy,*v) for k,v in ENERGY.items()}
    sm={k:trapezoid(sleep,*v) for k,v in SLEEPING.items()}
    mm={k:triangle(mobility,*v) for k,v in MOBILITY.items()}
    cuts={}
    for e,s,m,o in CH_RULES:
        a=min(em[e],sm[s],mm[m]); cuts[o]=max(cuts.get(o,0.),a)
    return sampled_centroid('ch',cuts,steps)


def choose_fuzzy_heads(nodes, p, r, rng, ratio, steps=100, mobile=True, sleep_values=None, *, score_trace=None):
    epoch = r // round(1/p)
    eligible = [n for n in nodes if n.alive and n.last_ch_epoch != epoch]
    t = threshold(p,r)
    k = sum(rng.random() < t for _ in eligible)
    if k == 0:
        return []
    if k == len(eligible):
        heads = eligible  # all must be elected regardless of ranking
    else:
        def score(n):
            e = n.energy / INITIAL_ENERGY
            s = sleep_values[n.id] if sleep_values is not None else sleep_value(e,ratio,steps)
            m = mobility_value(n.speed if mobile else 1., n.pause if mobile else 20., steps)
            z = fast_score(e,s,m,steps)
            if score_trace is not None:
                score_trace[n.id] = (s,m,z)
            return z
        heads = sorted(eligible, key=lambda n:(-score(n),n.id))[:k]
    for n in heads:
        n.last_ch_epoch = epoch
    return heads


def simulate(count=100, side=100., rounds=5000, p=.05, seed=42, mobile=True,
             use_sleep=False, steps=100, *, observer=None):
    if count < 1 or rounds < 1 or not math.isfinite(side) or side <= 0 or steps < 20:
        raise ValueError('positive nodes, rounds and area; steps >= 20')
    threshold(p,0)
    nodes = deploy(count,side,random.Random(seed))
    election_rng, mobility_rng = random.Random(seed+1), random.Random(seed+2)
    bs = (side/2,side/2)
    for n in nodes:
        new_waypoint(n,side,mobility_rng)
    wake = [0]*count
    ratio = 100.
    rows = [dict(round=0,alive=count,dead=0,residual_j=count*INITIAL_ENERGY,consumed_j=0.,
                 heads=0,offered=0,bs_packets=0,delivered=0,active=0,sleeping=0,th_wl=100.)]
    if observer is not None:
        observer(rows[0], nodes, [], [], [], None, {}, {}, wake if use_sleep else None, ratio)
    for r in range(rounds):
        live = [n for n in nodes if n.alive]
        if not live:
            break
        if mobile:
            for n in nodes:
                move(n,side,mobility_rng)
        active = [n for n in live if wake[n.id] <= r]
        values = ({n.id:sleep_value(n.energy/INITIAL_ENERGY,ratio,steps) for n in active}
                  if use_sleep else None)
        scores = {} if observer is not None else None
        events = [] if observer is not None else None
        before = {n.id: n.energy for n in nodes} if observer is not None else None
        ratio_in = ratio
        heads = choose_fuzzy_heads(active,p,r,election_rng,ratio,steps,mobile,values,score_trace=scores)
        attempted,packets,delivered = communicate(active,heads,bs,events=events)
        if use_sleep:
            for n in active:
                if n.alive:
                    wake[n.id] = r + 1 + math.ceil(values[n.id])
        if attempted:
            ratio = 100.*delivered/attempted
        alive = sum(n.alive for n in nodes)
        residual = math.fsum(n.energy for n in nodes)
        rows.append(dict(round=r+1,alive=alive,dead=count-alive,residual_j=residual,
                         consumed_j=count*INITIAL_ENERGY-residual,heads=len(heads),offered=len(live),
                         bs_packets=packets,delivered=delivered,active=attempted,
                         sleeping=len(live)-attempted,th_wl=ratio))
        if observer is not None:
            observer(rows[-1], nodes, [n.id for n in active], heads, events, before, scores, values or {}, wake if use_sleep else None, ratio_in)
    return rows


def metrics(rows, horizon):
    s = summarize(rows)
    active = sum(r.get('active',r['offered']) for r in rows)
    demand = rows[0]['alive']*horizon
    s.update(active_readings=active,sleep_suppressed=s['offered']-active,
             active_delivery_ratio=s['delivered']/active if active else None,
             fixed_horizon_demand=demand, fixed_horizon_delivery_ratio=s['delivered']/demand,
             delivered_per_round=s['delivered']/horizon)
    return s


class Tests(unittest.TestCase):
    def test_ranking(self):
        class RNG:
            def __init__(self): self.values=iter([.01,.9])
            def random(self): return next(self.values)
        low=Node(0,0,0,.1); high=Node(1,0,0,.95)
        self.assertEqual(choose_fuzzy_heads([low,high],.05,0,RNG(),100,100,False),[high])
    def test_epoch(self):
        ns=deploy(30,100,random.Random(42)); rng=random.Random(2)
        ids=[n.id for r in range(20) for n in choose_fuzzy_heads(ns,.05,r,rng,100,40,False)]
        self.assertEqual(sorted(ids),list(range(30)))
    def test_dead(self):
        self.assertEqual(choose_fuzzy_heads([Node(0,0,0,0)],.05,19,random.Random(2),100),[])
    def test_repeat(self):
        for mode in (False,True):
            self.assertEqual(simulate(12,rounds=40,use_sleep=mode,steps=40),simulate(12,rounds=40,use_sleep=mode,steps=40))
    def test_invariants(self):
        for mode in (False,True):
            rows=simulate(15,rounds=100,use_sleep=mode,steps=40)
            for a,b in zip(rows,rows[1:]):
                self.assertGreaterEqual(a['alive'],b['alive'])
                self.assertGreaterEqual(a['residual_j']+1e-12,b['residual_j'])
                self.assertAlmostEqual(b['residual_j']+b['consumed_j'],15)
                self.assertEqual(b['alive']+b['dead'],15)
                self.assertEqual(b['offered'],b['active']+b['sleeping'])
                self.assertLessEqual(b['delivered'],b['active'])
                self.assertLessEqual(b['heads'],b['active'])
    def test_sleep(self):
        rows=simulate(10,rounds=2,use_sleep=True,steps=40)
        self.assertEqual(rows[1]['active'],10)
        self.assertEqual(rows[2]['active'],0)
        self.assertEqual(rows[2]['sleeping'],10)
        self.assertEqual(rows[2]['delivered'],0)
        self.assertEqual(rows[2]['residual_j'],rows[1]['residual_j'])
    def test_no_sleep(self):
        rows=simulate(10,rounds=20,steps=40)
        self.assertTrue(all(r['sleeping']==0 for r in rows))
    def test_metrics(self):
        rows=simulate(10,rounds=20,use_sleep=True,steps=40); m=metrics(rows,20)
        self.assertEqual(m['fixed_horizon_demand'],200)
        self.assertEqual(m['offered'],m['active_readings']+m['sleep_suppressed'])
        self.assertLessEqual(m['fixed_horizon_delivery_ratio'],m['active_delivery_ratio'])
        self.assertIsNone(m['LND'])
    def test_precision(self):
        for e,s,p in [(.5,5,10),(.23,7.5,10),(.91,2,3),(.04,9,19)]:
            low=sleep_value(e,75,100); hi=sleep_value(e,75,10000)
            self.assertAlmostEqual(low,hi,delta=.01)
            ml=mobility_value(s,p,100); mh=mobility_value(s,p,10000)
            self.assertAlmostEqual(ml,mh,delta=.0003)
            self.assertAlmostEqual(cluster_head_score(e,low,ml,100)[0],cluster_head_score(e,hi,mh,10000)[0],delta=.001)
    def test_fast_equivalence(self):
        rng=random.Random(8)
        for _ in range(20):
            e,t,m=rng.random(),rng.uniform(0,100),rng.random()
            s=sleep_value(e,t,100)
            self.assertAlmostEqual(s,sleeping_time(t,512*e,100)[0],places=11)
            self.assertAlmostEqual(fast_score(e,s,m,100),cluster_head_score(e,s,m,100)[0],places=11)
    def test_baseline_metrics(self):
        rows=baseline(10,rounds=5); m=metrics(rows,5)
        self.assertEqual(m['sleep_suppressed'],0)
        self.assertEqual(m['delivery_ratio'],m['active_delivery_ratio'])


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--test',action='store_true')
    ap.add_argument('--nodes',type=int,default=100); ap.add_argument('--area',type=float,default=100)
    ap.add_argument('--rounds',type=int,default=5000); ap.add_argument('--p',type=float,default=.05)
    ap.add_argument('--seed',type=int,default=42); ap.add_argument('--static',action='store_true')
    ap.add_argument('--steps',type=int,default=100); ap.add_argument('--sleep',action='store_true')
    ap.add_argument('--output',default=None)
    a=ap.parse_args()
    if a.test:
        result=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
        raise SystemExit(0 if result.wasSuccessful() else 1)
    try:
        rows=simulate(a.nodes,a.area,a.rounds,a.p,a.seed,not a.static,a.sleep,a.steps)
    except ValueError as e: ap.error(str(e))
    mode='fuzzy_sleep' if a.sleep else 'fuzzy_leach'
    output=a.output or f'results/{mode}_seed{a.seed}.csv'
    write_csv(rows,output)
    print(f'{mode} | nodes={a.nodes} | area={a.area:g} m | p={a.p:g} | seed={a.seed} | mobile={not a.static} | steps={a.steps}')
    for k,v in metrics(rows,a.rounds).items():
        print(f'{k}: {"not reached" if v is None else format(v,".9f") if isinstance(v,float) else v}')
    print(f'CSV: {output}')

if __name__=='__main__': main()
