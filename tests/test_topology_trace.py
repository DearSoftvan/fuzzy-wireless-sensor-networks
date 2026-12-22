"""Tests of actual round snapshots. --reference checks the three saved seed-42 CSVs."""
import csv, math, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'simulation'))
import leach_simulation as leach
import fuzzy_leach_simulation as fuzzy
from topology_trace import simulate_trace
MODES=('leach','fuzzy_leach','fuzzy_sleep')

def run(mode,args,**kw):
    return leach.simulate(*args,**kw) if mode=='leach' else fuzzy.simulate(*args,mode=='fuzzy_sleep',100,**kw)

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data={m:simulate_trace(m,20,100,100,.05,42,True) for m in MODES}
    def test_same_rows(self):
        for mode,d in self.data.items():
            self.assertEqual(run(mode,(20,100,100,.05,42,True)),[f['row'] for f in d['frames']])
    def test_matched_mobility(self):
        coords=lambda f:[(n['id'],n['x'],n['y']) for n in f['nodes']]
        for fs in zip(*(d['frames'] for d in self.data.values())):
            self.assertEqual(coords(fs[0]),coords(fs[1])); self.assertEqual(coords(fs[0]),coords(fs[2]))
        self.assertNotEqual(coords(self.data['leach']['frames'][0]),coords(self.data['leach']['frames'][1]))
    def test_energy_roles_and_links(self):
        for d in self.data.values():
            for f in d['frames']:
                r=f['row']; ns=f['nodes']; idx={n['id']:n for n in ns}
                self.assertEqual(len(idx),20)
                self.assertAlmostEqual(math.fsum(n['energy'] for n in ns),r['residual_j'])
                self.assertEqual(sum(n['energy']>0 for n in ns),r['alive'])
                self.assertEqual(sum(n['role']=='head' for n in ns),r['heads'])
                self.assertEqual(sum(n['role']=='sleeping' for n in ns),r.get('sleeping',0))
                self.assertEqual(sum(n['role'] in ('head','member') for n in ns),r.get('active',r['offered']))
                self.assertEqual(sum(b is None and ok for a,b,ok in f['links']),r['bs_packets'])
                for n in ns: self.assertTrue(0<=n['x']<=100 and 0<=n['y']<=100 and 0<=n['energy']<=n['before']<=1)
                for a,b,ok in f['links']:
                    self.assertIn(idx[a]['role'],('head','member'))
                    if b is not None: self.assertEqual(idx[b]['role'],'head')
    def test_sleep(self):
        f=self.data['fuzzy_sleep']['frames'][2]
        self.assertEqual(f['row']['sleeping'],20); self.assertFalse(f['links'])
        self.assertTrue(all(n['role']=='sleeping' and n['energy']==n['before'] and n['wake_round']>2 for n in f['nodes']))
    def test_scores(self):
        f=next(f for f in self.data['fuzzy_leach']['frames'] if any(n['score'] is not None for n in f['nodes']))
        scored=[n for n in f['nodes'] if n['score'] is not None]
        expected=sorted(scored,key=lambda n:(-n['score'],n['id']))[:f['row']['heads']]
        self.assertEqual({n['id'] for n in expected},{n['id'] for n in f['nodes'] if n['role']=='head'})
        for n in scored: self.assertAlmostEqual(n['score'],fuzzy.fast_score(n['before'],n['sleep'],n['mobility'],100))
    def test_failed_hops(self):
        h=leach.Node(0,0,0,.0001); n=leach.Node(1,0,0); events=[]
        self.assertEqual(leach.communicate([h,n],[h],(0,0),events=events),(2,0,0)); self.assertEqual(events,[(1,0,False)])
        n=leach.Node(0,0,0,.0001); events=[]
        self.assertEqual(leach.communicate([n],[],(0,0),events=events),(1,0,0)); self.assertEqual(events,[(0,None,False)])
    def test_static(self):
        d=simulate_trace('leach',10,100,5,.05,42,False); coords=lambda f:[(n['x'],n['y']) for n in f['nodes']]
        self.assertTrue(all(coords(f)==coords(d['frames'][0]) for f in d['frames']))

def reference():
    for mode in MODES:
        with (ROOT/'results'/f'{mode}_seed42.csv').open(newline='') as f: old=list(csv.DictReader(f))
        traced=[]
        rows=run(mode,(100,100,5000,.05,42,True),observer=lambda row,*_:traced.append(dict(row)))
        assert traced==rows and len(old)==len(rows),mode
        for i,(a,b) in enumerate(zip(old,rows)):
            assert set(a)==set(b) and all(float(a[k])==float(b[k]) for k in b),(mode,i)
        print(f'REFERENCE PASS: {mode} | {len(rows)} rows identical to saved CSV',flush=True)

if __name__=='__main__':
    verify='--reference' in sys.argv
    if verify: sys.argv.remove('--reference')
    result=unittest.main(exit=False)
    if not result.result.wasSuccessful(): raise SystemExit(1)
    if verify: reference()
