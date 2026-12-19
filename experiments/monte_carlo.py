"""EXP-07: paired Monte Carlo runs of the existing LEACH models.
Place in experiments/. Python standard library only. Each completed run is
checkpointed atomically; identical configuration/source hashes required to
resume. Death times not observed by horizon stay empty, never imputed as events.
"""
import argparse
import csv
import hashlib
import json
import math
import multiprocessing as mp
import statistics as st
import sys
import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'simulation'))
from leach_simulation import simulate as baseline, threshold
from fuzzy_leach_simulation import simulate as fuzzy, metrics

MODES = ('leach', 'fuzzy_leach', 'fuzzy_sleep')
EVENTS = ('FND', 'HND', 'LND')
FIELDS = ('alive', 'residual_j', 'consumed_j', 'offered', 'delivered', 'bs_packets',
          'active_readings', 'sleep_suppressed', 'delivery_ratio', 'active_delivery_ratio',
          'fixed_horizon_delivery_ratio', 'joules_per_reading', 'delivered_per_round',
          'FND_restricted', 'HND_restricted', 'LND_restricted')

def atomic_json(path, obj):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    temp.replace(path)

def atomic_csv(path, rows):
    if not rows:
        raise ValueError('empty table')
    temp = path.with_suffix(path.suffix + '.tmp')
    with temp.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    temp.replace(path)

def source_hashes():
    paths = [Path(__file__), *(ROOT/'simulation'/n for n in ('energy_model.py','leach_simulation.py','fuzzy_leach_simulation.py')),
             *(ROOT/'controllers'/n for n in ('mobility_controller.py','sleeping_controller.py','cluster_head_controller.py'))]
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}

def config(nodes=100, area=100., rounds=5000, p=.05, seed_start=42, runs=50, steps=100, mobile=True, seed_stride=3):
    if min(nodes, rounds, runs) < 1 or not math.isfinite(area) or area <= 0 or steps < 20:
        raise ValueError('positive nodes, area, rounds, runs; steps >= 20')
    if seed_stride < 3:
        raise ValueError("seed stride must be >= 3: models use seed, seed+1, seed+2")
    threshold(p, 0)
    return dict(nodes=nodes, area=area, rounds=rounds, p=p, seed_start=seed_start,
                runs=runs, steps=steps, mobile=mobile, seed_stride=seed_stride)

def run_one(c, mode, seed):
    args = (c['nodes'], c['area'], c['rounds'], c['p'], seed, c['mobile'])
    rows = baseline(*args) if mode == 'leach' else fuzzy(*args, mode == 'fuzzy_sleep', c['steps'])
    result = dict(mode=mode, seed=seed, **metrics(rows, c['rounds']))
    for event in EVENTS:
        observed = result[event] is not None
        result[event+'_observed'] = int(observed)
        result[event+'_restricted'] = result[event] if observed else c['rounds']
    # Source data are per-round counts, not cumulative. Extend after total death
    # by zero activity, retaining the last energy/death state.
    curve = []
    total = 0
    for row in rows:
        total += row['delivered']
        curve.append(dict(round=row['round'], alive=row['alive'], residual_j=row['residual_j'],
                          delivered=row['delivered'], cumulative_delivered=total,
                          offered=row['offered'], bs_packets=row['bs_packets'], heads=row['heads'],
                          active=row.get('active',row['offered']), sleeping=row.get('sleeping',0)))
    for r in range(rows[-1]['round']+1,c['rounds']+1):
        curve.append(dict(round=r,alive=rows[-1]['alive'],residual_j=rows[-1]['residual_j'],
                          delivered=0,cumulative_delivered=total,offered=0,bs_packets=0,heads=0,active=0,sleeping=0))
    return result, curve

def stats(values):
    vals = [x for x in values if x is not None]
    return dict(n=len(vals),mean=st.mean(vals) if vals else None,
                sd=st.stdev(vals) if len(vals)>1 else None,
                minimum=min(vals) if vals else None,maximum=max(vals) if vals else None)

def summary_table(records):
    out=[]
    for mode in MODES:
        group=[r for r in records if r['mode']==mode]
        for field in EVENTS + FIELDS:
            vals=[r[field] for r in group]
            out.append(dict(mode=mode,metric=field,total_runs=len(group),
                            censored=sum(v is None for v in vals) if field in EVENTS else '',
                            **stats(vals)))
    return out

def paired_table(records):
    index={(r['mode'],r['seed']):r for r in records}
    seeds=sorted({r['seed'] for r in records})
    out=[]
    for mode in MODES[1:]:
        # Raw event times excluded: differences are not known if either censored.
        for field in FIELDS:
            pairs=[(index[mode,s][field],index['leach',s][field]) for s in seeds
                   if (mode,s) in index and ('leach',s) in index]
            delta=[a-b for a,b in pairs if a is not None and b is not None]
            out.append(dict(mode=mode,reference='leach',metric=field,total_pairs=len(pairs),**stats(delta)))
    return out

def curve_summary(out, c, records):
    fields=('alive','residual_j','delivered','cumulative_delivered','active','sleeping')
    table=[]
    # Stream one mode at a time; sum and sum of squares across seeds.
    for mode in MODES:
        group=[r for r in records if r['mode']==mode]
        n=len(group)
        if not n: continue
        accum=[[[0.,0.] for _ in fields] for _ in range(c['rounds']+1)]
        for record in group:
            path=out/'runs'/f"{mode}_seed{record['seed']}.csv"
            with path.open(newline='',encoding='utf-8') as f:
                for row in csv.DictReader(f):
                    for j,field in enumerate(fields):
                        x=float(row[field]); a=accum[int(row['round'])][j]; a[0]+=x; a[1]+=x*x
        for i,values in enumerate(accum):
            row=dict(mode=mode,round=i,n=n)
            for field,(s,ss) in zip(fields,values):
                row[field+'_mean']=s/n
                row[field+'_sd']=math.sqrt(max(0.,(ss-s*s/n)/(n-1))) if n>1 else None
            table.append(row)
    atomic_csv(out/'curves.csv',table)

def execute(c, out, workers=1):
    out=Path(out); out.mkdir(parents=True,exist_ok=True); (out/'runs').mkdir(exist_ok=True)
    manifest=dict(configuration=c, source_sha256=source_hashes(), python_version=sys.version.split()[0])
    path=out/'manifest.json'
    if path.exists():
        if json.loads(path.read_text())!=manifest:
            raise ValueError('Existing manifest differs. Use a new --output directory (config, code or Python changed).')
    else:
        if any((out/'runs').iterdir()): raise ValueError('runs directory is not empty without manifest')
        atomic_json(path,manifest)
    jobs=[(mode,s) for s in (c['seed_start']+i*c['seed_stride'] for i in range(c['runs'])) for mode in MODES]
    records=[]; pending=[]
    for mode,s in jobs:
        stem=out/'runs'/f'{mode}_seed{s}'
        if stem.with_suffix('.json').exists() and stem.with_suffix('.csv').exists():
            record=json.loads(stem.with_suffix('.json').read_text())
            if (record['mode'],record['seed']) != (mode,s): raise ValueError('checkpoint mismatch')
            records.append(record)
        else: pending.append((mode,s))
    print(f'Resumed {len(records)}/{len(jobs)}; pending {len(pending)}; workers={workers}',flush=True)
    def save(pair):
        record,curve=pair
        stem=out/'runs'/f"{record['mode']}_seed{record['seed']}"
        atomic_csv(stem.with_suffix('.csv'),curve)
        atomic_json(stem.with_suffix('.json'),record) # checkpoint only after curve is written
        records.append(record)
        print(f"[{len(records)}/{len(jobs)}] {record['mode']} seed={record['seed']} FND={record['FND']} delivered={record['delivered']}",flush=True)
    if workers==1:
        for mode,s in pending: save(run_one(c,mode,s))
    elif pending:
        with ProcessPoolExecutor(max_workers=workers,mp_context=mp.get_context('spawn')) as pool:
            futures=[pool.submit(run_one,c,mode,s) for mode,s in pending]
            for future in as_completed(futures): save(future.result())
    records.sort(key=lambda r:(MODES.index(r['mode']),r['seed']))
    atomic_csv(out/'per_run.csv',records)
    atomic_csv(out/'summary.csv',summary_table(records))
    atomic_csv(out/'paired_differences.csv',paired_table(records))
    curve_summary(out,c,records)
    print(f'COMPLETE: {len(records)}/{len(jobs)} simulations | {out}',flush=True)
    return records

class Tests(unittest.TestCase):
    def test_stats(self):
        self.assertEqual(stats([1,2,3,None]),dict(n=3,mean=2,sd=1,minimum=1,maximum=3))
    def test_no_events(self):
        self.assertIsNone(stats([None,None])['mean'])
    def test_single(self):
        self.assertIsNone(stats([3])['sd'])
    def test_invalid_config(self):
        with self.assertRaises(ValueError): config(p=.07)
    def test_censoring(self):
        r,curve=run_one(config(nodes=5,rounds=3),'leach',42)
        self.assertIsNone(r['FND']); self.assertEqual(r['FND_observed'],0); self.assertEqual(r['FND_restricted'],3)
        self.assertEqual(len(curve),4)
    def test_modes(self):
        c=config(nodes=8,rounds=30,steps=20)
        for mode in MODES:
            r,curve=run_one(c,mode,42)
            self.assertEqual(r['fixed_horizon_demand'],240)
            self.assertEqual(curve[-1]['cumulative_delivered'],r['delivered'])
            self.assertAlmostEqual(r['consumed_j']+r['residual_j'],8)
    def test_pairs(self):
        c=config(nodes=5,rounds=2,steps=20)
        rs=[run_one(c,m,42)[0] for m in MODES]
        self.assertTrue(all(r['total_pairs']==1 for r in paired_table(rs)))
    def test_resume(self):
        c=config(nodes=5,rounds=2,runs=1,steps=20)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(execute(c,d),execute(c,d))
            with self.assertRaises(ValueError): execute(dict(c,rounds=3),d)
            self.assertTrue((Path(d)/'curves.csv').exists())

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--test',action='store_true'); ap.add_argument('--nodes',type=int,default=100)
    ap.add_argument('--area',type=float,default=100.); ap.add_argument('--rounds',type=int,default=5000)
    ap.add_argument('--p',type=float,default=.05); ap.add_argument('--seed-start',type=int,default=42)
    ap.add_argument('--seed-stride',type=int,default=3); ap.add_argument('--runs',type=int,default=50); ap.add_argument('--steps',type=int,default=100)
    ap.add_argument('--static',action='store_true'); ap.add_argument('--workers',type=int,default=1)
    ap.add_argument('--output',default='results/monte_carlo')
    a=ap.parse_args()
    if a.test:
        result=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
        raise SystemExit(0 if result.wasSuccessful() else 1)
    try:
        if a.workers<1: raise ValueError('workers must be positive')
        c=config(a.nodes,a.area,a.rounds,a.p,a.seed_start,a.runs,a.steps,not a.static,a.seed_stride)
        execute(c,a.output,a.workers)
    except ValueError as e: ap.error(str(e))

if __name__=='__main__': main()
