"""Sleeping time controller: independent reimplementation of Zaidi & Bouazzi (2026).
DOI: 10.1155/dsn/9944557, section 3.2, Table 1, Equation 5.
Membership parameters and universes are from the paper. The nine rule
consequents are OUR design, not reported by the authors. Low battery and
poor transmission efficiency favor longer sleep (energy-first heuristic).
The paper's 0..512 battery scale is retained as a logical scale, not an
8-bit ADC specification. Output is a multiplier of the sampling period.
MIN AND/implication, MAX aggregation, numerical centroid; standard library only.
"""
import argparse
import math

TH_WL = {'low': (-80,-20,20,80), 'medium': (20,80,120,180), 'high': (120,180,220,280)}
BATTERY = {'low': (-200,-50,50,200), 'medium': (50,200,300,450), 'high': (300,450,550,700)}
OUTPUT = {'low': (-20,-5,5,20), 'medium': (5,20,30,45), 'high': (30,45,55,70)}
# Reconstructed rule base: row = Th/WL, column = battery.
RULES = [
    ('low','low','high'), ('low','medium','high'), ('low','high','medium'),
    ('medium','low','high'), ('medium','medium','medium'), ('medium','high','low'),
    ('high','low','medium'), ('high','medium','low'), ('high','high','low'),
]


def trapezoid(x, a, b, c, d):
    """Trapezoidal membership for a < b <= c < d."""
    if x <= a or x >= d:
        return 0.0
    if x < b:
        return (x-a)/(b-a)
    if x <= c:
        return 1.0
    return (d-x)/(d-c)


def sleeping_time(throughput, battery, steps=10000):
    """Return sampling-period multiplier, input memberships and rule trace."""
    if not (0 <= throughput <= 200 and 0 <= battery <= 512):
        raise ValueError('Th/WL must be 0..200 and battery 0..512.')
    if not isinstance(steps, int) or steps < 2:
        raise ValueError('steps must be an integer >= 2')
    tm = {k: trapezoid(throughput,*v) for k,v in TH_WL.items()}
    bm = {k: trapezoid(battery,*v) for k,v in BATTERY.items()}
    trace = [(i,min(tm[t],bm[b]),out) for i,(t,b,out) in enumerate(RULES,1)]
    cuts = {k: max(a for _,a,out in trace if out == k) for k in OUTPUT}
    area = moment = 0.0
    for i in range(steps+1):
        z = 50*i/steps
        mu = max(min(cuts[k],trapezoid(z,*v)) for k,v in OUTPUT.items())
        weight = 0.5 if i in (0,steps) else 1.0
        area += weight*mu
        moment += weight*z*mu
    if area == 0:
        raise ValueError('No active rule; centroid is undefined.')
    return moment/area, tm, bm, trace


def self_test():
    assert trapezoid(100,*TH_WL['medium']) == 1
    assert trapezoid(125,*BATTERY['low']) == .5
    assert trapezoid(125,*BATTERY['medium']) == .5
    z, _, _, trace = sleeping_time(100,125)
    assert [(i,a,o) for i,a,o in trace if a>0] == [(4,.5,'high'),(5,.5,'medium')]
    assert math.isclose(z,645/22,abs_tol=1e-6)
    assert math.isclose(sleeping_time(100,50)[0],43,abs_tol=1e-6)
    assert math.isclose(sleeping_time(100,250)[0],25,abs_tol=1e-6)
    assert math.isclose(sleeping_time(200,512)[0],7,abs_tol=1e-6)
    for t in (0,20,50,80,100,150,200):
        for b in (0,50,125,250,375,450,512):
            assert 0 <= sleeping_time(t,b,1000)[0] <= 50
    for t in (0,50,100,150,200):
        # Endpoint trend only: clipped shoulder centroids can be locally non-monotone.
        assert sleeping_time(t,0,1000)[0] >= sleeping_time(t,512,1000)[0]
    print('PASS: 8 analytic/membership checks + 49 grid range checks + 5 battery endpoint checks')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--throughput',type=float,default=100,help='Th/WL in percent (paper scale 0..200)')
    parser.add_argument('--battery',type=float,default=125,help='battery level, logical scale 0..512')
    parser.add_argument('--sampling-time',type=float,default=1,help='sampling period in seconds')
    parser.add_argument('--test',action='store_true')
    args = parser.parse_args()
    if not math.isfinite(args.sampling_time) or args.sampling_time <= 0:
        parser.error('--sampling-time must be positive and finite')
    if args.test:
        self_test()
    z, tm, bm, rules = sleeping_time(args.throughput,args.battery)
    print(f'Th/WL: {args.throughput:g}% | Battery: {args.battery:g}/512')
    print('Th/WL memberships:',tm)
    print('Battery memberships:',bm)
    print('Active rules:')
    for i,a,out in rules:
        if a > 0:
            print(f'  R{i}: alpha={a:.6f}, consequent={out}')
    print(f'Sleeping time multiplier Z = {z:.8f}')
    print(f'Sleeping time = {z*args.sampling_time:.8f} s (sampling period {args.sampling_time:g} s)')
