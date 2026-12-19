"""Cluster head controller: independent reimplementation of Zaidi & Bouazzi (2026).
DOI: 10.1155/dsn/9944557, Figure 2, Table 1, Figure 6, Figure 7 and Table 3.
All 27 rule consequents follow Table 3 in original order. Residual energy
vertices are read from Figure 2. Sleeping and mobility memberships reuse
our previous controllers. The five equally spaced output triangles are OUR
reconstruction, not published parameters. We follow Figure 7 (Mamdani,
MIN implication, MAX aggregation, centroid) despite Section 4's conflicting
Sugeno statement. The output is a suitability score, not a calibrated
probability. Integrated mode assumes battery = 512 * normalized energy.
"""
import argparse
import math

# Support both direct script execution and package imports.
if __package__:
    from .mobility_controller import triangle, OUTPUT as MOBILITY, mobility_factor
    from .sleeping_controller import trapezoid, OUTPUT as SLEEPING, sleeping_time
else:
    from mobility_controller import triangle, OUTPUT as MOBILITY, mobility_factor
    from sleeping_controller import trapezoid, OUTPUT as SLEEPING, sleeping_time

ENERGY = {'low': (0,0,.4), 'medium': (.2,.5,.8), 'high': (.6,1,1)}
OUTPUT = {
    'very_low': (0,0,.25), 'low': (0,.25,.5),
    'medium': (.25,.5,.75), 'high': (.5,.75,1),
    'very_high': (.75,1,1),
}
# Table 3: energy (low, medium, high), sleeping (high, medium, low),
# mobility (low, moderate, high). The rows retain the paper's numbering.
RULES = [
    ('low','high','low','medium'),
    ('low','high','moderate','low'),
    ('low','high','high','very_low'),
    ('low','medium','low','low'),
    ('low','medium','moderate','very_low'),
    ('low','medium','high','very_low'),
    ('low','low','low','very_low'),
    ('low','low','moderate','very_low'),
    ('low','low','high','very_low'),
    ('medium','high','low','very_high'),
    ('medium','high','moderate','high'),
    ('medium','high','high','medium'),
    ('medium','medium','low','high'),
    ('medium','medium','moderate','medium'),
    ('medium','medium','high','low'),
    ('medium','low','low','medium'),
    ('medium','low','moderate','low'),
    ('medium','low','high','low'),
    ('high','high','low','very_high'),
    ('high','high','moderate','high'),
    ('high','high','high','medium'),
    ('high','medium','low','very_high'),
    ('high','medium','moderate','high'),
    ('high','medium','high','medium'),
    ('high','low','low','high'),
    ('high','low','moderate','medium'),
    ('high','low','high','low'),
]


def cluster_head_score(energy, sleeping, mobility, steps=10000):
    """Return Z, energy/sleep/mobility memberships, and all 27 rule activations.

    energy = current/initial energy; sleeping = multiplier of sampling period;
    mobility = normalized mobility factor. Numerical composite trapezoidal
    integration is used on [0,1]. All inputs must be within their universes.
    """
    if not (0 <= energy <= 1 and 0 <= sleeping <= 50 and 0 <= mobility <= 1):
        raise ValueError('Energy and mobility must be 0..1; sleeping must be 0..50.')
    if not isinstance(steps,int) or steps < 2:
        raise ValueError('steps must be an integer >= 2')
    em = {k: triangle(energy,*v) for k,v in ENERGY.items()}
    sm = {k: trapezoid(sleeping,*v) for k,v in SLEEPING.items()}
    mm = {k: triangle(mobility,*v) for k,v in MOBILITY.items()}
    trace = [(i,min(em[e],sm[s],mm[m]),o) for i,(e,s,m,o) in enumerate(RULES,1)]
    cuts = {k: max(a for _,a,o in trace if o == k) for k in OUTPUT}
    active = [(cuts[k],v) for k,v in OUTPUT.items() if cuts[k] > 0]
    area = moment = 0.0
    for i in range(steps+1):
        z = i/steps
        mu = max((min(a,triangle(z,*v)) for a,v in active),default=0.0)
        weight = .5 if i in (0,steps) else 1.
        area += weight*mu
        moment += weight*z*mu
    if area == 0:
        raise ValueError('No sampled output area; centroid is undefined. Increase steps.')
    return moment/area, em, sm, mm, trace


def integrated_score(energy, throughput, speed, pause, steps=10000):
    """Run all three controllers. Battery scale mapping is an assumption."""
    if not 0 <= energy <= 1:
        raise ValueError('Energy must be 0..1.')
    sleep = sleeping_time(throughput,512*energy,steps)[0]
    mobility = mobility_factor(speed,pause,steps)[0]
    result = cluster_head_score(energy,sleep,mobility,steps)
    return sleep, mobility, result


def self_test():
    # 8 analytic/membership/rule checks (one check per assert).
    assert len(RULES) == len({r[:3] for r in RULES}) == 27
    assert triangle(.5,*ENERGY['medium']) == 1
    assert math.isclose(triangle(.3,*ENERGY['low']),.25,abs_tol=1e-12)
    z, _, _, _, trace = cluster_head_score(.5,37.5,.5)
    assert [(i,a,o) for i,a,o in trace if a>0] == [(11,.5,'high'),(14,.5,'medium')]
    assert math.isclose(z,.625,abs_tol=1e-7)
    assert math.isclose(cluster_head_score(.5,25,.5)[0],.5,abs_tol=1e-7)
    assert math.isclose(cluster_head_score(0,0,1)[0],1/12,abs_tol=1e-7)
    assert math.isclose(cluster_head_score(1,50,0)[0],11/12,abs_tol=1e-7)
    # Test all 27 rules individually using one-hot input memberships.
    ev={'low':0,'medium':.5,'high':1}
    sv={'low':0,'medium':25,'high':50}
    mv={'low':0,'moderate':.5,'high':1}
    centers={'very_low':1/12,'low':.25,'medium':.5,'high':.75,'very_high':11/12}
    for i,(e,s,m,o) in enumerate(RULES,1):
        z,*_,trace=cluster_head_score(ev[e],sv[s],mv[m],2000)
        assert [(j,a,out) for j,a,out in trace if a>0] == [(i,1.,o)]
        assert math.isclose(z,centers[o],abs_tol=1e-6)
    # 125 combinations for coverage; not a statistical network validation.
    for e in (0,.25,.5,.75,1):
        for s in (0,12.5,25,37.5,50):
            for m in (0,.25,.5,.75,1):
                assert 0 <= cluster_head_score(e,s,m,400)[0] <= 1
    s,m,r=integrated_score(.5,100,5,10)
    assert math.isclose(s,25,abs_tol=1e-6)
    assert math.isclose(m,.5,abs_tol=1e-7)
    assert math.isclose(r[0],.5,abs_tol=1e-7)
    print('PASS: 8 analytic/membership checks + 27 rule scenarios + 125 grid range checks + 3 integration checks')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--energy',type=float,default=.5,help='normalized remaining energy, 0..1')
    p.add_argument('--sleeping',type=float,default=None,help='sleep multiplier, 0..50 (direct mode default: 37.5)')
    p.add_argument('--mobility',type=float,default=None,help='mobility factor, 0..1 (direct mode default: 0.5)')
    p.add_argument('--integrated',action='store_true',help='compute sleep and mobility using the other controllers')
    p.add_argument('--throughput',type=float,default=100,help='Th/WL in percent, integrated mode')
    p.add_argument('--speed',type=float,default=5,help='m/s, integrated mode')
    p.add_argument('--pause',type=float,default=10,help='seconds, integrated mode')
    p.add_argument('--test',action='store_true')
    a=p.parse_args()
    if a.test:
        self_test()
    try:
        if a.integrated:
            if a.sleeping is not None or a.mobility is not None:
                p.error('--integrated computes sleeping and mobility; do not supply them directly')
            s,m,result=integrated_score(a.energy,a.throughput,a.speed,a.pause)
            print(f'Integrated: Th/WL={a.throughput:g}% | Battery={512*a.energy:g}/512 | Speed={a.speed:g} m/s | Pause={a.pause:g} s')
        else:
            s=37.5 if a.sleeping is None else a.sleeping
            m=.5 if a.mobility is None else a.mobility
            result=cluster_head_score(a.energy,s,m)
    except ValueError as exc:
        p.error(str(exc))
    z,em,sm,mm,trace=result
    print(f'Energy: {a.energy:g} | Sleeping multiplier: {s:.8f} | Mobility: {m:.8f}')
    for label,values in [('Energy',em),('Sleeping',sm),('Mobility',mm)]:
        print(label+' memberships:',{k:round(v,8) for k,v in values.items()})
    print('Active rules:')
    for i,alpha,out in trace:
        if alpha>1e-12:  # Suppress floating-point noise in display only.
            print(f'  R{i}: alpha={alpha:.6f}, consequent={out}')
    print(f'CH selection score Z = {z:.8f}')


if __name__ == '__main__':
    main()
