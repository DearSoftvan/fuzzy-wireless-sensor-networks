"""EXP-08: validate and plot completed Monte Carlo results. Requires matplotlib.
Usage: python3 experiments/analyze_results.py --input results/monte_carlo
"""
import argparse
import csv
import json
import math
import statistics as st
from pathlib import Path

MODES = ('leach', 'fuzzy_leach', 'fuzzy_sleep')
LABELS = dict(zip(MODES, ('LEACH', 'Fuzzy LEACH', 'Fuzzy LEACH + Sleep')))
EVENTS = ('FND', 'HND', 'LND')


def read_csv(path):
    with path.open(newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(folder, expected_runs):
    config = json.loads((folder / 'manifest.json').read_text())['configuration']
    n, horizon, nodes = (int(config[k]) for k in ('runs', 'rounds', 'nodes'))
    require(n == expected_runs and n >= 2, f'Expected {expected_runs} runs per mode; manifest has {n}.')
    seeds = [config['seed_start'] + i*config['seed_stride'] for i in range(n)]
    expected = {(m,s) for m in MODES for s in seeds}
    for mode, seed in expected:
        stem = folder/'runs'/f'{mode}_seed{seed}'
        require(stem.with_suffix('.csv').is_file() and stem.with_suffix('.json').is_file(), f'Missing checkpoint: {stem.name}')
    records = read_csv(folder/'per_run.csv')
    keys = [(r['mode'],int(r['seed'])) for r in records]
    require(len(keys)==len(expected) and set(keys)==expected, 'Missing, duplicate or unexpected per-run entries.')
    for r in records:
        for e in EVENTS:
            observed = int(r[e+'_observed'])
            require(observed in (0,1), 'Invalid event flag')
            t = int(r[e]) if r[e] else None
            require((t is not None)==bool(observed), 'Inconsistent event flag')
            require(t is None or 1<=t<=horizon, 'Invalid event time')
            require(int(r[e+'_restricted']) == (t if t is not None else horizon), 'Invalid restricted event time')
        require(int(r['fixed_horizon_demand'])==nodes*horizon, 'Demand mismatch')
        require(0<=int(r['delivered'])<=int(r['active_readings'])<=int(r['offered'])<=nodes*horizon, 'Reading count mismatch')
        require(math.isclose(float(r['residual_j'])+float(r['consumed_j']),nodes,abs_tol=1e-7), 'Energy balance mismatch')
        require(math.isclose(float(r['fixed_horizon_delivery_ratio']),int(r['delivered'])/(nodes*horizon),abs_tol=1e-9), 'Delivery ratio mismatch')
    curves = {m:[] for m in MODES}
    for r in read_csv(folder/'curves.csv'):
        curves[r['mode']].append(r)
    for mode, rows in curves.items():
        rows.sort(key=lambda r:int(r['round']))
        require([int(r['round']) for r in rows]==list(range(horizon+1)), f'Invalid curve rounds: {mode}')
        require(all(int(r['n'])==n for r in rows), f'Incomplete curve: {mode}')
        group=[r for r in records if r['mode']==mode]
        for field, metric in [('alive','alive'),('residual_j','residual_j'),('cumulative_delivered','delivered')]:
            require(math.isclose(float(rows[-1][field+'_mean']),st.mean(float(r[metric]) for r in group),rel_tol=1e-8,abs_tol=1e-7), f'Curve endpoint mismatch: {mode} {field}')
    return config, records, curves


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def analyze(config, records, curves, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    out.mkdir(parents=True,exist_ok=True)
    n,horizon,nodes=(config[k] for k in ('runs','rounds','nodes'))
    groups={m:[r for r in records if r['mode']==m] for m in MODES}
    metrics={'alive':'Alive nodes at horizon','residual_j':'Residual energy (J)', 'consumed_j':'Consumed energy (J)', 'delivered':'Delivered readings','fixed_horizon_delivery_ratio':'Fixed-horizon demand coverage (%)','active_delivery_ratio':'Active delivery ratio (%)','joules_per_reading':'Energy per delivered reading (mJ)','delivered_per_round':'Delivered readings per horizon round'}
    scale={'fixed_horizon_delivery_ratio':100,'active_delivery_ratio':100,'joules_per_reading':1000}
    rows=[]
    for m,g in groups.items():
        for key in (*EVENTS,*[e+'_restricted' for e in EVENTS],*metrics):
            vals=[float(r[key])*scale.get(key,1) for r in g if r[key]!='']
            rows.append(dict(mode=m,metric=key,n=len(vals),total=n,censored=n-len(vals) if key in EVENTS else '',mean=st.mean(vals) if vals else '',sd=st.stdev(vals) if len(vals)>1 else ''))
    write_csv(out/'report_metrics.csv',rows)
    by_mode={m:{int(r['seed']):r for r in g} for m,g in groups.items()}
    deltas=[]
    for mode in MODES[1:]:
        for key in (*[e+'_restricted' for e in EVENTS],*metrics):
            d=[(float(r[key])-float(by_mode['leach'][seed][key]))*scale.get(key,1) for seed,r in by_mode[mode].items() if r[key]!='' and by_mode['leach'][seed][key]!='']
            deltas.append(dict(mode=mode,reference='leach',metric=key,n=len(d),mean_difference=st.mean(d) if d else '',sd_difference=st.stdev(d) if len(d)>1 else ''))
    write_csv(out/'paired_report.csv',deltas)
    specs=[('alive','Alive nodes','alive_nodes',nodes),('residual_j','Residual energy (J)','residual_energy',nodes),('cumulative_delivered','Cumulative delivered readings','cumulative_delivery',nodes*horizon)]
    for key,ylabel,name,upper in specs:
        fig,ax=plt.subplots(figsize=(8,4.7),layout='constrained')
        for m in MODES:
            rr=curves[m]; x=[int(r['round']) for r in rr]; y=[float(r[key+'_mean']) for r in rr]; sd=[float(r[key+'_sd']) for r in rr]
            line,=ax.plot(x,y,label=LABELS[m],linewidth=1.8)
            ax.fill_between(x,[max(0,a-b) for a,b in zip(y,sd)],[min(upper,a+b) for a,b in zip(y,sd)],alpha=.12,color=line.get_color())
        ax.set(xlabel='Round',ylabel=ylabel,xlim=(0,horizon)); ax.grid(alpha=.2); ax.legend(); ax.set_title(f'Mean ± 1 SD | {n} runs per method')
        fig.savefig(out/f'{name}.png',dpi=220); plt.close(fig)
    # Actual observed event proportions, not imputed death times.
    for e in EVENTS:
        fig,ax=plt.subplots(figsize=(8,4.7),layout='constrained')
        for m in MODES:
            times=sorted(int(r[e]) for r in groups[m] if r[e]); unique=sorted(set(times)); x=[0]+unique+[horizon]; y=[0]+[sum(t<=v for t in times)/n for v in unique]+[len(times)/n]
            ax.step(x,y,where='post',label=f'{LABELS[m]} ({len(times)}/{n} observed)')
        ax.set(xlabel='Round',ylabel='Fraction of runs reaching event',xlim=(0,horizon),ylim=(0,1.04),title=f'{e}: cumulative observed event fraction')
        ax.grid(alpha=.2); ax.legend(); fig.savefig(out/f'{e.lower()}_events.png',dpi=220); plt.close(fig)
    for key,name in [('fixed_horizon_delivery_ratio','demand_coverage'),('joules_per_reading','energy_per_reading')]:
        fig,ax=plt.subplots(figsize=(8,4.7),layout='constrained')
        rr=[next(r for r in rows if r['mode']==m and r['metric']==key) for m in MODES]
        # Missing energy-per-reading is undefined, never converted to zero.
        xs=[i for i,r in enumerate(rr) if r['mean']!='']; yy=[rr[i]['mean'] for i in xs]; errors=[rr[i]['sd'] if rr[i]['sd']!='' else 0 for i in xs]
        ax.bar(xs,yy,yerr=errors,capsize=5); ax.set_xticks(range(3),[LABELS[m] for m in MODES]); ax.set_ylabel(metrics[key]); ax.set_title(f'Mean ± 1 SD | {n} runs per method'); ax.grid(axis='y',alpha=.2)
        fig.savefig(out/f'{name}.png',dpi=220); plt.close(fig)
    def fmt(r):
        if r['mean']=='': return 'Not observed' if r['metric'] in EVENTS else 'Undefined'
        v=f"{r['mean']:.4g}"+(f" ± {r['sd']:.4g}" if r['sd']!='' else '')
        return v+f" (n={r['n']})" if r['n']!=n else v
    lines=['# Monte Carlo results', '', f'{n} paired seeds per method; {nodes} nodes; {horizon} rounds; area {config["area"]} × {config["area"]} m.', '', '| Metric | LEACH | Fuzzy LEACH | Fuzzy + Sleep |','|---|---:|---:|---:|']
    for k in (*EVENTS,*[e+'_restricted' for e in EVENTS],*metrics):
        label=metrics.get(k,k.replace('_restricted',' (restricted)'))
        lines.append('| '+label+' | '+' | '.join(fmt(next(r for r in rows if r['mode']==m and r['metric']==k)) for m in MODES)+' |')
    lines+=['','Raw event means are conditional on observed events; they are not full lifetime estimates when censored. Restricted times are min(event time, horizon). Error bars and bands denote sample SD, not confidence intervals. Coverage uses all initial nodes × horizon as denominator. Paired differences are descriptive, not significance tests.']
    (out/'report_summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('\n'.join(lines)); print(f'COMPLETE: {3*n} validated simulations | {out}')


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--input',type=Path,default=Path('results/monte_carlo')); ap.add_argument('--output',type=Path); ap.add_argument('--expected-runs',type=int,default=50)
    a=ap.parse_args()
    try: analyze(*load(a.input,a.expected_runs),a.output or a.input/'analysis')
    except (ValueError, OSError, KeyError, ImportError) as e: ap.exit(1,f'ERROR: {e}\n')

if __name__=='__main__': main()
