"""Independent reconstruction of Zaidi & Bouazzi (2026), section 3.3.3.
DOI: 10.1155/dsn/9944557. Membership vertices read from Figure 6.
Pause axis has inconsistent ticks; assume a linear 0..20 s axis, and
interpret the blue/green/red curves as Short/Medium/Long respectively.
MIN implication, MAX aggregation, numerical centroid. No dependencies.
"""
import argparse
import math


def triangle(x, a, b, c):
    """Triangular membership, including left/right shoulder triangles."""
    if x < a or x > c:
        return 0.0
    if x == b:
        return 1.0
    if x < b:
        return (x-a)/(b-a)
    return (c-x)/(c-b)


SPEED = {'low': (1,1,5), 'medium': (3,5,7), 'high': (5,10,10)}
PAUSE = {'short': (0,0,8), 'medium': (4,10,16), 'long': (12,20,20)}
OUTPUT = {'low': (0,0,.5), 'moderate': (.25,.5,.75), 'high': (.5,1,1)}
# Section 3.3.3: rules 1 through 9, in the original order.
RULES = [
    ('low','short','moderate'), ('low','medium','low'), ('low','long','low'),
    ('medium','short','moderate'), ('medium','medium','moderate'), ('medium','long','low'),
    ('high','short','high'), ('high','medium','high'), ('high','long','moderate'),
]


def mobility_factor(speed, pause, steps=10000):
    if not (1 <= speed <= 10 and 0 <= pause <= 20):
        raise ValueError('Speed must be 1..10 m/s and pause 0..20 s.')
    if steps < 2:
        raise ValueError('steps must be >= 2')
    speed_mu = {k: triangle(speed, *v) for k,v in SPEED.items()}
    pause_mu = {k: triangle(pause, *v) for k,v in PAUSE.items()}
    trace = [(i, min(speed_mu[s], pause_mu[p]), out)
             for i,(s,p,out) in enumerate(RULES, 1)]
    strengths = {k: max(a for _,a,out in trace if out == k) for k in OUTPUT}
    # Composite trapezoidal integration of the aggregated fuzzy set.
    area = moment = 0.0
    for i in range(steps+1):
        z = i/steps
        mu = max(min(strengths[k], triangle(z,*v)) for k,v in OUTPUT.items())
        weight = 0.5 if i in (0,steps) else 1.0
        area += weight*mu
        moment += weight*z*mu
    if area == 0:
        raise ValueError('No active rule; centroid is undefined.')
    return moment/area, speed_mu, pause_mu, trace


def self_test():
    assert triangle(7.5,*SPEED['high']) == .5
    assert triangle(10,*PAUSE['medium']) == 1
    assert math.isclose(mobility_factor(7.5,10)[0],29/36,abs_tol=1e-7)
    assert math.isclose(mobility_factor(5,10)[0],.5,abs_tol=1e-7)
    assert math.isclose(mobility_factor(1,20)[0],1/6,abs_tol=1e-7)
    assert math.isclose(mobility_factor(10,0)[0],5/6,abs_tol=1e-7)
    for s in (1,3,5,7,10):
        for p in (0,4,8,10,12,16,20):
            assert 0 <= mobility_factor(s,p,1000)[0] <= 1
    print('PASS: 6 analytic/membership checks + 35 grid range checks')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--speed',type=float,default=7.5)
    parser.add_argument('--pause',type=float,default=10)
    parser.add_argument('--test',action='store_true')
    args = parser.parse_args()
    if args.test:
        self_test()
    z, sm, pm, rules = mobility_factor(args.speed,args.pause)
    print(f'Speed: {args.speed:g} m/s | Pause: {args.pause:g} s')
    print('Speed memberships:',sm)
    print('Pause memberships:',pm)
    print('Active rules:')
    for i,a,out in rules:
        if a > 0:
            print(f'  R{i}: alpha={a:.6f}, consequent={out}')
    print(f'Mobility factor Z = {z:.8f} ({100*z:.4f}%)')
