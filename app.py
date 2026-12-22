"""Local presentation dashboard. Place in the project root; no extra dependencies."""
import argparse
import csv
import json
import math
import sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'simulation'))
from controllers import mobility_controller as mob, sleeping_controller as sleep, cluster_head_controller as ch
import leach_simulation as leach
import fuzzy_leach_simulation as fuzzy
from topology_trace import simulate_trace

MODES = ('leach', 'fuzzy_leach', 'fuzzy_sleep')

def num(q, key, default, lo, hi, integer=False):
    try:
        x = float(str(q.get(key, [default])[0]).strip().replace(',', '.'))
    except (ValueError, TypeError):
        raise ValueError(f'{key}: enter a number (decimal point or comma)') from None
    if not math.isfinite(x) or not lo <= x <= hi or (integer and x != int(x)):
        raise ValueError(f'{key} must be between {lo} and {hi}' + (' (integer)' if integer else ''))
    return int(x) if integer else x

def laboratory(q):
    e = num(q,'energy',.5,0,1); t = num(q,'throughput',100,0,200)
    v = num(q,'speed',5,1,10); p = num(q,'pause',10,0,20)
    ts = num(q,'sampling',1,.01,60)
    integrated = q.get('integrated',['1'])[0]=='1'
    if integrated:
        b, st, m = 512*e, 0., 0.
    else:
        b = num(q,'battery',256,0,512); st = num(q,'sleeping',37.5,0,50)
        m = num(q,'mobility',.5,0,1)
    sr=sleep.sleeping_time(t,b); mr=mob.mobility_factor(v,p)
    if integrated: st,m=sr[0],mr[0]
    cr=ch.cluster_head_score(e,st,m)
    def pack(result, inputs, rules, out, mf, xmax, title):
        z, *rest=result; trace=rest.pop()
        cuts={k:max((a for _,a,o in trace if o==k),default=0) for k in out}
        points=[]
        for i in range(201):
            x=xmax*i/200; vals=[mf(x,*params) for params in out.values()]
            points.append([x, max(min(cuts[k],val) for k,val in zip(out,vals)),*vals])
        return dict(title=title,z=z,inputs=[dict(name=n,value=v,memberships=mu) for (n,v),mu in zip(inputs,rest)],
                    rules=[dict(id=i,alpha=a,antecedents=rules[i-1][:-1],out=o) for i,a,o in trace],
                    sets=list(out),points=points,xmax=xmax)
    return dict(integrated=integrated,battery=b,sleeping=st,mobility=m,sleep_seconds=sr[0]*ts,
                controllers=[pack(mr,[('Speed (m/s)',v),('Pause (s)',p)],mob.RULES,mob.OUTPUT,mob.triangle,1,'Mobility factor'),
                pack(sr,[('Th/WL (%)',t),('Battery',b)],sleep.RULES,sleep.OUTPUT,sleep.trapezoid,50,'Sleeping time multiplier'),
                pack(cr,[('Residual energy',e),('Sleep multiplier',st),('Mobility',m)],ch.RULES,ch.OUTPUT,ch.triangle,1,'Cluster head score')])

def live(q):
    n=num(q,'nodes',30,1,100,True); r=num(q,'rounds',150,1,500,True)
    side=num(q,'area',100,10,500); seed=num(q,'seed',42,0,1000000,True)
    p=num(q,'p',.05,.01,1); leach.threshold(p,0)
    mobile=q.get('mobile',['1'])[0]=='1'
    output={}
    for mode in MODES:
        rows=leach.simulate(n,side,r,p,seed,mobile) if mode=='leach' else fuzzy.simulate(n,side,r,p,seed,mobile,mode=='fuzzy_sleep',100)
        metrics=fuzzy.metrics(rows,r)
        cumulative=0; curve=[]
        for row in rows:
            cumulative+=row['delivered']; curve.append([row['round'],row['alive'],row['residual_j'],cumulative])
        if rows[-1]['round']<r: curve.append([r,0,0,cumulative])
        output[mode]=dict(metrics=metrics,curve=curve)
    return dict(nodes=n,rounds=r,seed=seed,results=output)

def topology(q):
    mode=q.get('mode',['leach'])[0]
    n=num(q,'nodes',100,1,100,True); r=num(q,'rounds',150,1,500,True)
    side=num(q,'area',100,10,500); seed=num(q,'seed',42,0,1000000,True)
    p=num(q,'p',.05,.01,1); leach.threshold(p,0)
    mobile=q.get('mobile',['1'])[0]=='1'
    return simulate_trace(mode,n,side,r,p,seed,mobile,100)

def read_csv(path):
    with path.open(newline='',encoding='utf-8') as f: return list(csv.DictReader(f))

def saved():
    base=ROOT/'results'/'monte_carlo'
    metrics=read_csv(base/'analysis'/'report_metrics.csv')
    raw=read_csv(base/'per_run.csv')
    seeds={m:{row['seed'] for row in raw if row['mode']==m} for m in MODES}
    if len(raw)!=150 or len(seeds['leach'])!=50 or any(v!=seeds['leach'] for v in seeds.values()):
        raise ValueError('Expected 150 runs and 50 paired seeds; saved results are incomplete.')
    significance=base/'analysis'/'paired_significance_results.csv'
    images=['alive_nodes.png','residual_energy.png','cumulative_delivery.png','fnd_events.png','hnd_events.png','lnd_events.png','demand_coverage.png','energy_per_reading.png']
    return dict(metrics=metrics,significance=read_csv(significance) if significance.is_file() else [],images=[x for x in images if (base/'analysis'/x).is_file()],runs=len(raw))

HTML=r'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Fuzzy Wireless Sensor Networks</title>
<style>
:root{color-scheme:light;--ink:#142a3b;--muted:#526577;--line:#d6e0e8;--blue:#086a91;--bg:#f4f7fa}*{box-sizing:border-box}body{margin:0;font:15px/1.55 system-ui,sans-serif;color:var(--ink);background:var(--bg)}header{background:#153547;color:white;padding:25px max(20px,calc((100% - 1180px)/2));}header h1{margin:0;font-size:clamp(22px,4vw,34px)}header p{margin:5px 0;color:#d2e3ec}main{max-width:1180px;margin:auto;padding:20px}nav{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:20px}button{border:1px solid var(--line);border-radius:8px;background:white;color:var(--ink);font:inherit;padding:10px 16px;cursor:pointer}button.primary,nav button.active{background:var(--blue);color:white;border-color:var(--blue)}button:disabled{opacity:.6;cursor:wait}.panel{background:white;border:1px solid var(--line);border-radius:12px;padding:18px;margin-bottom:16px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}.inputs{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:12px}label{display:flex;flex-direction:column;gap:4px;font-size:13px;font-weight:600}input[type=number],input[type=text],select{padding:8px;border:1px solid #aabac7;border-radius:5px;font:inherit;width:100%}.check{display:flex;flex-direction:row;align-items:center;margin:12px 0}h2,h3{line-height:1.25;margin:0 0 12px}h2{font-size:23px}h3{font-size:18px}.muted,small{color:var(--muted)}.z{font-size:30px;font-weight:700;color:var(--blue);font-variant-numeric:tabular-nums}.tablewrap{overflow:auto}table{border-collapse:collapse;width:100%;font-size:13px}th,td{text-align:left;border-bottom:1px solid var(--line);padding:7px 8px;white-space:nowrap}th{background:#edf3f7}td:last-child{font-variant-numeric:tabular-nums}.status{min-height:24px;color:var(--muted)}.err{color:#a02020}svg{width:100%;height:auto;display:block}details{margin-top:12px}summary{cursor:pointer;font-weight:600}.images img{width:100%;height:auto;border:1px solid var(--line);border-radius:6px}.tag{display:inline-block;background:#e6f0f5;padding:3px 8px;border-radius:6px;margin:2px;font-size:12px}footer{max-width:1180px;margin:auto;padding:0 20px 20px;color:var(--muted)}[hidden]{display:none!important}a{color:var(--blue)}

.topbar,.topcontrols{display:flex;align-items:center;gap:10px;flex-wrap:wrap;justify-content:space-between}.topcontrols{justify-content:flex-start;margin:12px 0}.topcontrols label{min-width:110px}.topstats{display:grid;grid-template-columns:repeat(auto-fit,minmax(105px,1fr));gap:8px;margin-top:14px}.topstats>div{background:#f4f7fa;padding:9px;border-radius:7px}.topstats strong{display:block;font-size:18px;font-variant-numeric:tabular-nums}.toplayout{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:12px}.toplegend{display:flex;flex-wrap:wrap;gap:8px 14px;font-size:12px}.toplegend i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px}#topdetail td{white-space:normal}#topseek{width:100%;accent-color:var(--blue)}@media(max-width:780px){.toplayout{grid-template-columns:1fr}}
.chartlegend{display:flex;flex-wrap:wrap;gap:8px 18px;margin:8px 0;align-items:center}.legenditem{display:inline-flex;align-items:center;gap:7px;font-weight:700;font-size:13px;white-space:nowrap}.swatch{display:inline-block;width:14px;height:14px;border:1px solid #33414a;border-radius:2px;flex:none;background:var(--series)}.legendline{width:29px;height:12px;display:inline-block;flex:none}.chartscroll{overflow-x:auto}.chartscroll svg.comparison{min-width:620px}.toplegend i{border-radius:2px;width:13px;height:13px;border:1px solid #33414a;vertical-align:middle}.toplegend span{font-weight:600}.chartnote{font-size:12px;color:var(--muted)}
</style><header><h1>Fuzzy Wireless Sensor Networks</h1><p>Independent reimplementation · Safvan Öztürk · Mamdani / centroid</p></header><main>
<nav><button data-tab="lab" class="active">1 · Fuzzy laboratory</button><button data-tab="sim">2 · Network simulation</button><button data-tab="topology">3 · Live WSN topology</button><button data-tab="exp">4 · Monte Carlo results</button></nav>
<section id="lab"><div class="panel"><h2>Fuzzy logic laboratory</h2><p class="muted">Inspect fuzzification, MIN rule firing, MAX aggregation and centroid defuzzification. Integrated mode uses the first two controller outputs in the third.</p><form id="labform"><label class="check"><input type="checkbox" id="integrated" checked> Integrated mode</label><div class="inputs" id="labinputs"></div><p><button class="primary">Calculate Z</button> <button type="button" id="example">Hand-calculation example</button></p></form><div id="labstatus" class="status" role="status"></div></div><div id="labresult"></div></section>
<section id="sim" hidden><div class="panel"><h2>Live network comparison</h2><p class="muted">Same seed, initial deployment and mobility inputs for all three methods. A short demonstration (up to 500 rounds), not the full 50-seed experiment. CH ratio must be the reciprocal of an integer (e.g. 0.05, 0.10, 0.20).</p><form id="simform"><div class="inputs" id="siminputs"></div><label class="check"><input type="checkbox" id="mobile" checked> Random Waypoint mobility</label><button class="primary">Run all three methods</button></form><div id="simstatus" class="status" role="status"></div></div><div id="simresult"></div></section>
<section id="topology" hidden><div class="panel"><h2>Live WSN topology</h2><p class="muted">Replay recorded states from the actual Python simulation engine. Each frame is one communication round; energy is measured after the round. No generated or illustrative node positions.</p>
<form id="topform"><div class="inputs"><label>Algorithm<select id="topmode"><option value="leach">LEACH</option><option value="fuzzy_leach">Fuzzy LEACH</option><option value="fuzzy_sleep">Fuzzy LEACH + Sleep</option></select></label><label>Nodes<input id="topnodes" type="text" inputmode="numeric" value="100"></label><label>Area side (m)<input id="toparea" type="text" inputmode="decimal" value="100"></label><label>Rounds (max 500)<input id="toprounds" type="text" inputmode="numeric" value="150"></label><label>CH ratio<input id="topp" type="text" inputmode="decimal" value="0.05"></label><label>Seed<input id="topseed" type="text" inputmode="numeric" value="42"></label></div><label class="check"><input id="topmobile" type="checkbox" checked> Random Waypoint mobility</label><button class="primary">Run and record topology</button></form><div id="topstatus" class="status" role="status"></div></div>
<div id="topview" hidden><div class="panel"><div class="topbar"><div><h3 id="topheading"></h3><div id="topmeta" class="muted"></div></div><div><strong id="topframe"></strong></div></div><div class="topcontrols"><button id="topplay" type="button" class="primary">Play</button><button id="topprev" type="button">Previous</button><button id="topnext" type="button">Next</button><button id="topreset" type="button">Restart</button><label>Playback speed<select id="toprate"><option value="1000">1 round/s</option><option value="400" selected>2.5 rounds/s</option><option value="100">10 rounds/s</option></select></label><label class="check"><input id="toplinks" type="checkbox" checked> Show attempted links</label></div><label>Round<input id="topseek" type="range" min="0" value="0" max="0" step="1"></label><div id="topstats" class="topstats"></div></div>
<div class="toplayout"><div class="panel"><h3>Network field</h3><svg id="topmap" viewBox="0 0 650 650" aria-label="Recorded WSN node locations and transmission attempts"></svg><div class="toplegend"><span style="color:#2478b3"><i style="background:#2478b3"></i>Active member</span><span style="color:#16805e"><i style="background:#16805e"></i>Cluster head</span><span style="color:#697786"><i style="background:#697786"></i>Sleeping</span><span style="color:#b54450"><i style="background:#b54450"></i>Dead after round</span><span style="color:#a45b1b"><i style="background:#d68b15"></i>Base station</span><span style="color:#b54450"><i style="background:#b54450"></i>Dashed red: failed hop</span><span style="color:#16805e"><i style="background:#16805e"></i>Green dashed: successful BS hop</span></div><p class="muted">Links are actual attempted hops in this round, not radio coverage. A successful member hop does not guarantee delivery to BS. No MAC/PHY or interference model.</p></div><div class="panel"><h3>Node inspector</h3><label>Selected sensor<select id="topnode"></select></label><div id="topdetail"></div><p class="muted">Score, mobility factor and sleep multiplier show values actually evaluated by the engine. A score can be absent when ranking was unnecessary or the node was ineligible. Sleep applies to communication, not motion.</p></div></div></div></section>
<section id="exp" hidden><div class="panel"><h2>Saved Monte Carlo experiments</h2><p class="muted">Read directly from results/monte_carlo. Means ± sample SD; restricted lifetime is not an observed death time. Confidence intervals are unadjusted; p-values use Holm correction.</p><button id="reload">Reload results</button><div id="expstatus" class="status" role="status"></div></div><div id="expresult"></div></section>
</main><footer>Research reference: <a href="https://doi.org/10.1155/dsn/9944557">Zaidi &amp; Bouazzi (2026)</a>. Sleep rules, CH output sets and integration/election details are independent reconstruction choices. Ideal links and zero sleep energy are model assumptions.</footer>
<script>
const $=id=>document.getElementById(id), modes=['leach','fuzzy_leach','fuzzy_sleep'], names=['LEACH','Fuzzy LEACH','Fuzzy + Sleep'], colors=['#33414A','#087E83','#A45B1B'], dashes=['','9 5','2 5'], mfcolors=['#33414A','#2165a2','#16754d','#a45b1b','#a83245'];
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=(x,d=4)=>x===null||x===''||x===undefined?'Not observed':Number(x).toLocaleString('en-US',{maximumFractionDigits:d});
const specs=[['energy','Residual energy (0–1)',.5,0,1,.01],['throughput','Th/WL (%)',100,0,200,1],['speed','Speed (m/s)',5,1,10,.1],['pause','Pause (s)',10,0,20,.1],['sampling','Sampling period (s)',1,.01,60,.01],['battery','Battery (0–512)',256,0,512,'any'],['sleeping','Sleep multiplier',37.5,0,50,'any'],['mobility','Mobility factor',.5,0,1,'any']];
const sims=[['nodes','Nodes',30,1,100,1],['rounds','Rounds',150,1,500,1],['area','Area side (m)',100,10,500,1],['p','CH ratio',.05,.01,1,.01],['seed','Seed',42,0,1000000,1]];
function inputs(target,s){$(target).innerHTML=s.map(([k,n,v,l,h,step])=>`<label>${n}<input required ${['nodes','rounds','seed'].includes(k)?`type="number" min="${l}" max="${h}" step="1"`:`type="text" inputmode="decimal" title="${l} to ${h}; use comma or point"`} id="${k}" value="${v}"></label>`).join('')}
inputs('labinputs',specs);inputs('siminputs',sims);
function toggle(){for(const k of ['battery','sleeping','mobility'])$(k).disabled=$('integrated').checked;}
$('integrated').onchange=toggle;toggle();
function query(s){return new URLSearchParams(s.map(([k])=>[k,$(k).value]))}
function table(head,rows){return `<div class="tablewrap"><table><thead><tr>${head.map(v=>`<th>${names.includes(v)?legendItem(v,colors[names.indexOf(v)]):esc(v)}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${r.map(v=>`<td>${esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`}
async function request(url,status,button,render){if(button)button.disabled=true;$(status).className='status';$(status).textContent='Calculating…';try{const res=await fetch(url), data=await res.json();if(!res.ok)throw Error(data.error);render(data);$(status).textContent='Complete.'}catch(e){$(status).className='status err';$(status).textContent=e.message}finally{if(button)button.disabled=false}}
function legendItem(n,c,dash=null){return `<span class="legenditem" style="color:${c};--series:${c}"><i class="swatch" aria-hidden="true"></i>${dash===null?'':`<svg class="legendline" viewBox="0 0 29 12" aria-hidden="true"><line x1="1" y1="6" x2="28" y2="6" stroke="${c}" stroke-width="3" stroke-dasharray="${dash}"/></svg>`}${esc(n)}</span>`}
function graph(series,xmax,ymax,xlabel,ylabel,area=false,marker=null){
 const compare=!area, right=compare?572:590, width=compare?810:610, X=x=>57+(right-57)*x/xmax,Y=y=>210-180*y/ymax;
 const line=p=>p.map(([x,y])=>`${X(x)},${Y(y)}`).join(' ');
 // Place endpoint labels in separate vertical slots, leaving data coordinates unchanged.
 const ends=compare?series.map((s,i)=>({s,i,p:s.p.at(-1),y:Y(s.p.at(-1)[1])})).sort((a,b)=>a.y-b.y||a.i-b.i):[];
 for(let i=0;i<ends.length;i++)ends[i].labelY=Math.max(32,ends[i].y,i?ends[i-1].labelY+25:32);
 if(ends.length&&ends.at(-1).labelY>210){ends.at(-1).labelY=210;for(let i=ends.length-2;i>=0;i--)ends[i].labelY=Math.min(ends[i].labelY,ends[i+1].labelY-25)}
 const arrows=ends.map(({s,i,p,y,labelY})=>`<path class="endpoint-leader" d="M${right+4} ${y} L${right+17} ${y} L${right+42} ${labelY} H${right+54}" fill="none" stroke="${s.c}" stroke-width="1.5"/><path d="M${right+4} ${y} l5 -3 m-5 3 l5 3" fill="none" stroke="${s.c}" stroke-width="1.5"/><text class="endpoint-label" x="${right+60}" y="${labelY+4}" fill="${s.c}" font-size="13" font-weight="700">${esc(s.n)}: ${fmt(p[1],ylabel.includes('energy')?6:2)}</text>`).join('');
 return `<div class="chartscroll"><svg class="${compare?'comparison':''}" viewBox="0 0 ${width} 252" role="img" aria-label="${esc(ylabel)}"><g stroke="#d6e0e8">${[0,.25,.5,.75,1].map(v=>`<line x1="57" x2="${right}" y1="${Y(ymax*v)}" y2="${Y(ymax*v)}"/>`).join('')}</g><g font-size="12" fill="#33414A">${[0,.25,.5,.75,1].map(v=>`<text x="51" y="${Y(ymax*v)+4}" text-anchor="end">${fmt(ymax*v,2)}</text><text x="${X(xmax*v)}" y="226" text-anchor="middle">${fmt(xmax*v,2)}</text>`).join('')}<text x="57" y="15">${esc(ylabel)}</text><text x="${(57+right)/2}" y="246" text-anchor="middle">${esc(xlabel)}</text></g><path d="M57 30V210H${right}" fill="none" stroke="#526577"/>${series.map((s,i)=>`${area&&i===series.length-1?`<polygon points="${X(s.p[0][0])},210 ${line(s.p)} ${X(s.p.at(-1)[0])},210" fill="${s.c}" opacity=".17"/>`:''}<polyline points="${line(s.p)}" fill="none" stroke="${s.c}" stroke-width="${compare?(i===0?4:2.8):area&&i<series.length-1?1.7:2.8}" ${compare?`stroke-dasharray="${dashes[i]}"`:area&&i<series.length-1?'stroke-dasharray="5 3"':''} stroke-linejoin="round"/>`).join('')}${arrows}${marker===null?'':`<line x1="${X(marker)}" x2="${X(marker)}" y1="30" y2="210" stroke="#142a3b" stroke-dasharray="4 3"/><text x="${Math.max(95,Math.min(right-40,X(marker)))}" y="25" text-anchor="middle" font-size="11">Z=${fmt(marker,4)}</text>`}</svg></div><div class="chartlegend">${series.map((s,i)=>legendItem(s.n,s.c,compare?dashes[i]:null)).join('')}</div>${compare?'<div class="chartnote">End labels are separated for readability; leader lines point to the actual final values. Solid / dashed / dotted lines distinguish overlapping methods.</div>':''}`;
}
function renderLab(d){if(d.integrated){for(const k of ['battery','sleeping','mobility'])$(k).value=Number(d[k].toFixed(8))} $('labresult').innerHTML=d.controllers.map((c,i)=>`<article class="panel"><h3>${i+1}. ${esc(c.title)}</h3><div class="z">Z = ${c.z.toFixed(8)}</div>${i===1?`<p>Sleeping duration: ${fmt(d.sleep_seconds,6)} s</p>`:''}<div class="grid"><div><h3>Input memberships</h3>${c.inputs.map(a=>`<strong>${esc(a.name)} = ${fmt(a.value,6)}</strong><div>${Object.entries(a.memberships).map(([k,v])=>`<span class="tag">${esc(k)}: ${fmt(v,6)}</span>`).join('')}</div>`).join('')}<h3 style="margin-top:14px">Active rules (${c.rules.filter(r=>r.alpha>0).length}/${c.rules.length})</h3>${table(['Rule','IF (AND)','THEN','α'],c.rules.filter(r=>r.alpha>0).map(r=>['R'+r.id,r.antecedents.join(' / '),r.out,fmt(r.alpha,8)]))}<details><summary>Full rule trace</summary>${table(['Rule','IF (AND)','THEN','α'],c.rules.map(r=>['R'+r.id,r.antecedents.join(' / '),r.out,fmt(r.alpha,8)]))}</details></div><div><h3>Output aggregation</h3>${graph([...c.sets.map((n,j)=>({n,c:mfcolors[j],p:c.points.map(p=>[p[0],p[j+2]])})),{n:'Aggregated MAX',c:'#633bb6',p:c.points.map(p=>[p[0],p[1]])}],c.xmax,1,'Output universe','Membership',true,c.z)}<small>Centroid uses 10,000 integration intervals; plot samples 201 display points.</small></div></div></article>`).join('')}
$('labform').onsubmit=e=>{e.preventDefault();const q=query(specs);q.set('integrated',$('integrated').checked?'1':'0');request('/api/lab?'+q,'labstatus',e.submitter,renderLab)};
$('example').onclick=()=>{$('integrated').checked=false;toggle();for(const [k,v] of Object.entries({energy:.5,throughput:100,speed:7.5,pause:10,battery:125,sleeping:37.5,mobility:.5,sampling:1}))$(k).value=v;$('labform').requestSubmit()};
function renderSim(d){const ms=modes.map(m=>d.results[m].metrics);const rows=[['FND',...ms.map(m=>fmt(m.FND))],['HND',...ms.map(m=>fmt(m.HND))],['LND',...ms.map(m=>fmt(m.LND))],['Alive',...ms.map(m=>fmt(m.alive))],['Residual J',...ms.map(m=>fmt(m.residual_j))],['Delivered readings',...ms.map(m=>fmt(m.delivered))],['Fixed demand coverage (%)',...ms.map(m=>fmt(m.fixed_horizon_delivery_ratio*100))],['Energy / reading (mJ)',...ms.map(m=>m.joules_per_reading===null?'N/A':fmt(m.joules_per_reading*1000,6))]];$('simresult').innerHTML=`<div class="panel"><h3>Single-seed comparison · ${d.seed}</h3>${table(['Metric',...names],rows)}</div>`+[[1,d.nodes,'Alive nodes'],[2,d.nodes,'Residual energy (J)'],[3,Math.max(1,...ms.map(m=>m.delivered)),'Cumulative delivered readings']].map(([idx,max,title])=>`<div class="panel"><h3>${title}</h3>${graph(modes.map((m,i)=>({n:names[i],c:colors[i],p:d.results[m].curve.map(r=>[r[0],r[idx]])})),d.rounds,max,'Round',title)}</div>`).join('')}
$('simform').onsubmit=e=>{e.preventDefault();const q=query(sims);q.set('mobile',$('mobile').checked?'1':'0');request('/api/sim?'+q,'simstatus',e.submitter,renderSim)};
function renderExp(d){const index=Object.fromEntries(d.metrics.map(r=>[r.mode+'|'+r.metric,r]));const metrics=[...new Set(d.metrics.map(r=>r.metric))];$('expresult').innerHTML=`<div class="panel"><h3>${d.runs} runs · 50 paired seeds</h3>${table(['Metric',...names],metrics.map(k=>[({'fixed_horizon_delivery_ratio':'Demand coverage (%)','active_delivery_ratio':'Active delivery (%)','joules_per_reading':'Energy per reading (mJ)','residual_j':'Residual energy (J)','consumed_j':'Consumed energy (J)'})[k]||k,...modes.map(m=>{const r=index[m+'|'+k];return !r||r.mean===''?'Not observed':fmt(r.mean,6)+' ± '+fmt(r.sd,6)})]))}</div><div class="panel"><h3>Paired significance (method − LEACH)</h3>${d.significance.length?table(['Method','Metric','Mean Δ','95% CI','Holm p','Wilcoxon Holm p','Unit'],d.significance.map(r=>[r.mode,r.metric,fmt(r.mean_difference,7),r.ci95_low===''||r.ci95_high===''?'N/A':`[${fmt(r.ci95_low,7)}, ${fmt(r.ci95_high,7)}]`,r.p_holm?Number(r.p_holm).toExponential(3):'N/A',r.wilcoxon_p_holm?Number(r.wilcoxon_p_holm).toExponential(3):'N/A',r.unit])):'Significance CSV not available.'}</div><div class="grid images">${d.images.map(n=>`<article class="panel"><h3>${esc(n.replace('.png','').replaceAll('_',' '))}</h3><a href="/plot/${n}" target="_blank" rel="noopener"><img src="/plot/${n}" alt="${esc(n)}" loading="lazy"></a></article>`).join('')}</div>`}
$('reload').onclick=()=>request('/api/results','expstatus',$('reload'),renderExp);
let topData=null,topIndex=0,topSelected=0,topTimer=null;
const topColors={initial:'#64748b',member:'#2478b3',head:'#16805e',sleeping:'#697786',dead:'#b54450'};
function topPause(){if(topTimer!==null)clearInterval(topTimer);topTimer=null;$('topplay').textContent='Play'}
function topStart(){if(!topData)return;if(topIndex===topData.frames.length-1)topIndex=0;drawTop();topTimer=setInterval(()=>{if(topIndex>=topData.frames.length-1){topPause();return}topIndex++;drawTop();if(topIndex===topData.frames.length-1)topPause()},Number($('toprate').value));$('topplay').textContent='Pause'}
function topSet(i){topPause();topIndex=Math.max(0,Math.min(topData.frames.length-1,i));drawTop()}
function topRender(d){topPause();topData=d;topIndex=0;topSelected=0;$('topview').hidden=false;$('topseek').max=d.frames.length-1;$('topnode').innerHTML=d.frames[0].nodes.map(n=>`<option value="${n.id}">Node ${n.id}</option>`).join('');$('topheading').textContent=names[modes.indexOf(d.mode)];$('topmeta').textContent=`${d.nodes} nodes · ${d.area} × ${d.area} m · seed ${d.seed} · p=${d.p} · ${d.mobile?'mobile':'static'}`;drawTop()}
function drawTop(){const d=topData,f=d.frames[topIndex],r=f.row,sc=560/d.area,px=x=>45+x*sc,py=y=>605-y*sc,byId=new Map(f.nodes.map(n=>[n.id,n]));$('topframe').textContent=`Round ${r.round} / ${d.rounds}`+(topIndex===d.frames.length-1&&r.round<d.rounds?' · all nodes dead':'');$('topseek').value=topIndex;
const metrics=[['Alive (end)',r.alive],['Dead (end)',r.dead],['Active (start)',r.active??r.offered],['Sleeping (start)',r.sleeping??0],['Selected CH',r.heads],['Delivered (round)',r.delivered],['Residual J',fmt(r.residual_j,6)]];
$('topstats').innerHTML=metrics.map(([k,v])=>`<div><small>${k}</small><strong>${v}</strong></div>`).join('');let svg='<rect x="45" y="45" width="560" height="560" fill="#f7fafc" stroke="#b4c4ce"/>';
for(let j=0;j<=4;j++){let v=d.area*j/4;svg+=`<path d="M${px(v)} 45V605 M45 ${py(v)}H605" stroke="#dce5ea" stroke-width="1"/><text x="${px(v)}" y="623" font-size="11" text-anchor="middle" fill="#526577">${fmt(v,2)}</text><text x="37" y="${py(v)+4}" font-size="11" text-anchor="end" fill="#526577">${fmt(v,2)}</text>`}
svg+='<text x="325" y="643" text-anchor="middle" font-size="12" fill="#526577">x (m)</text><text x="12" y="325" text-anchor="middle" transform="rotate(-90 12 325)" font-size="12" fill="#526577">y (m)</text>';
if($('toplinks').checked)for(const [src,dst,ok] of f.links){const a=byId.get(src),b=dst===null?{x:d.bs[0],y:d.bs[1]}:byId.get(dst);const color=!ok?'#b54450':dst===null?'#16805e':'#7895a7';svg+=`<line x1="${px(a.x)}" y1="${py(a.y)}" x2="${px(b.x)}" y2="${py(b.y)}" stroke="${color}" stroke-width="${dst===null?2:1.2}" opacity="${dst===null||!ok?.85:.48}" ${dst===null||!ok?'stroke-dasharray="5 3"':''}/>`}
for(const n of f.nodes){const role=n.energy<=0?'dead':n.role,selected=n.id===topSelected,rad=role==='head'?8:5;svg+=`<g data-node="${n.id}" style="cursor:pointer"><title>Node ${n.id}: ${role}, ${fmt(n.energy,6)} J</title>${selected?`<circle cx="${px(n.x)}" cy="${py(n.y)}" r="12" fill="none" stroke="#142a3b" stroke-width="2.5"/>`:''}<circle cx="${px(n.x)}" cy="${py(n.y)}" r="${rad}" fill="${topColors[role]}" stroke="white" stroke-width="1.2"/>${role==='head'||selected?`<text x="${px(n.x)+10}" y="${py(n.y)-8}" font-size="11" font-weight="600" fill="#142a3b">${n.id}</text>`:''}</g>`}
svg+=`<rect x="${px(d.bs[0])-9}" y="${py(d.bs[1])-9}" width="18" height="18" rx="2" fill="#d68b15" stroke="#fff" stroke-width="2" pointer-events="none"/><text x="${px(d.bs[0])+13}" y="${py(d.bs[1])-12}" font-size="12" font-weight="700" fill="#142a3b" pointer-events="none">BS</text>`;
$('topmap').innerHTML=svg;$('topnode').value=topSelected;
const n=byId.get(topSelected),v=x=>x===null||x===undefined?'N/A':fmt(x,8),links=f.links.filter(a=>a[0]===n.id||a[1]===n.id);$('topdetail').innerHTML=`<div class="z" style="font-size:23px;margin:12px 0">${v(n.energy)} J</div><div style="height:9px;background:#e6edf1;border-radius:5px"><div style="height:9px;width:${Math.max(0,Math.min(100,n.energy*100))}%;background:#16805e;border-radius:5px"></div></div>`+table(['State / input','Recorded value'],[['Round role',n.role],['Status after round',n.energy>0?'Alive':'Dead'],['Position (m)',`${v(n.x)}, ${v(n.y)}`],['Energy before (J)',v(n.before)],['Energy used (J)',v(n.before-n.energy)],['Assigned speed (m/s)',v(n.speed)],['Planned pause (s)',v(n.pause)],['Pause remaining (s)',v(n.pause_left)],['Th/WL input (%)',v(f.ratio_in)],['Sleep multiplier',v(n.sleep)],['Mobility factor',v(n.mobility)],['CH score (Z)',v(n.score)],['Wake round',v(n.wake_round)]])+`<h3 style="margin-top:16px">Attempted hops</h3>`+(links.length?table(['From','To','Hop result'],links.map(([a,b,ok])=>['Node '+a,b===null?'BS':'Node '+b,ok?'Success':'Failed'])):'<p class="muted">No attempted hop for this node in this round.</p>');$('topprev').disabled=topIndex===0;$('topnext').disabled=topIndex===d.frames.length-1}
$('topform').onsubmit=e=>{e.preventDefault();topPause();const q=new URLSearchParams(['mode','nodes','area','rounds','p','seed'].map(k=>[k,$('top'+k).value]));q.set('mobile',$('topmobile').checked?'1':'0');request('/api/topology?'+q,'topstatus',e.submitter,topRender)};
$('topplay').onclick=()=>topTimer===null?topStart():topPause();$('topprev').onclick=()=>topSet(topIndex-1);$('topnext').onclick=()=>topSet(topIndex+1);$('topreset').onclick=()=>topSet(0);$('topseek').oninput=()=>topSet(Number($('topseek').value));$('toprate').onchange=()=>{if(topTimer!==null){topPause();topStart()}};$('toplinks').onchange=()=>drawTop();$('topnode').onchange=()=>{topSelected=Number($('topnode').value);drawTop()};$('topmap').onclick=e=>{const n=e.target.closest('[data-node]');if(n){topSelected=Number(n.dataset.node);drawTop()}};

let loaded=false;document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{document.querySelectorAll('nav button').forEach(x=>x.classList.toggle('active',x===b));if(b.dataset.tab!=='topology')topPause();for(const id of ['lab','sim','topology','exp'])$(id).hidden=id!==b.dataset.tab;if(b.dataset.tab==='exp'&&!loaded){loaded=true;$('reload').click()}});$('labform').requestSubmit();
</script></html>'''

class Handler(BaseHTTPRequestHandler):
    def send(self,status,data,content_type):
        self.send_response(status); self.send_header('Content-Type',content_type); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        u=urlparse(self.path); q=parse_qs(u.query)
        try:
            if u.path=='/': return self.send(200,HTML.encode(),'text/html; charset=utf-8')
            if u.path=='/api/lab': result=laboratory(q)
            elif u.path=='/api/sim': result=live(q)
            elif u.path=='/api/results': result=saved()
            elif u.path=='/api/topology': result=topology(q)
            elif u.path.startswith('/plot/'):
                name=u.path.removeprefix('/plot/')
                allowed={'alive_nodes.png','residual_energy.png','cumulative_delivery.png','fnd_events.png','hnd_events.png','lnd_events.png','demand_coverage.png','energy_per_reading.png'}
                if name not in allowed: raise FileNotFoundError('Plot not found')
                return self.send(200,(ROOT/'results'/'monte_carlo'/'analysis'/name).read_bytes(),'image/png')
            else: return self.send(404,b'{"error":"Not found"}','application/json')
            return self.send(200,json.dumps(result,allow_nan=False).encode(),'application/json')
        except (ValueError,FileNotFoundError) as exc:
            return self.send(400,json.dumps({'error':str(exc)}).encode(),'application/json')
        except Exception as exc:
            print(f'Error: {exc}',file=sys.stderr)
            return self.send(500,b'{"error":"Internal error; inspect terminal."}','application/json')

def self_test():
    a=laboratory({}); assert abs(a['controllers'][2]['z']-.5)<1e-7
    b=laboratory({'integrated':['0'],'speed':['7.5'],'battery':['125']}); assert abs(b['controllers'][0]['z']-29/36)<1e-6; assert abs(b['controllers'][1]['z']-645/22)<1e-6; assert abs(b['controllers'][2]['z']-.625)<1e-7
    c=live({'nodes':['10'],'rounds':['5']}); assert set(c['results'])==set(MODES)
    for r in c['results'].values(): assert abs(r['metrics']['residual_j']+r['metrics']['consumed_j']-10)<1e-8
    try: laboratory({'speed':['0']})
    except ValueError: pass
    else: raise AssertionError('Invalid speed accepted')
    localized=laboratory({'integrated':['0'],'speed':['7,5'],'battery':['125'],'energy':['0,5'],'sleeping':['37,5'],'mobility':['0,5']})
    assert localized == b
    assert laboratory({'battery':['invalid'],'sleeping':['invalid'],'mobility':['invalid']}) == a
    for invalid in ('7,5,2','NaN','11'):
        try: laboratory({'speed':[invalid]})
        except ValueError: pass
        else: raise AssertionError('Invalid localized speed accepted')
    t=topology({'mode':['fuzzy_sleep'],'nodes':['10'],'rounds':['5']}); assert len(t['frames'])==6; assert t['frames'][2]['row']['sleeping']==10
    print('PASS: topology API and sleeping states')
    print('PASS: integrated example, 3 independent hand calculations, 3 simulation energy balances, input validation, decimal comma, disabled inputs')

def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--port',type=int,default=8000); parser.add_argument('--test',action='store_true'); args=parser.parse_args()
    if args.test: return self_test()
    with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as server:
        print(f'Open http://127.0.0.1:{args.port} | Stop: Ctrl+C',flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
if __name__=='__main__': main()
