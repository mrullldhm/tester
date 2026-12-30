# ruff: noqa: E501
"""Builds the browsable path list from paths.csv -> studies/four_cases/claude/page/{index.html,paths.csv}.

    PYTHONPATH=. .venv/bin/python -m studies.four_cases.claude.page
"""

import pandas as pd

from .run import OUT

KEEP = ["fin1", "fin2", "fin3", "fin4", "nxt1", "nxt2", "nxt3", "nxt4", "t_kid", "t_end"]

HTML = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Four-case path list</title>
<meta name="claude:search" content="Browsable list of candle paths for crude oil: how each ordered set of child candles (inside, high only, low only, both) inside a parent candle ended, with a random-coin comparison. Pick a timeframe and number of closed children, filter, sort, and compare paths side by side. White page with small candle drawings and bars.">
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;600&display=swap" rel="stylesheet">
<style>
:root{color-scheme:light dark;--bg:light-dark(#fff,#07130d);--ink:light-dark(#0b0b10,#eef5f0);--dim:light-dark(#55605a,#a3b5aa);--mist:light-dark(#eaf9f1,#0f2419);--line:light-dark(#d5ddd8,#24382d);--up:light-dark(#00824e,#2fd08a);--dn:light-dark(#c22a2a,#ff8080);--band:#00a862}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 Inter,system-ui,sans-serif;overflow-x:clip}
h1,h2{font-family:"Space Grotesk",Inter,sans-serif;line-height:1.08;margin:0;text-wrap:balance}h1{font-size:clamp(30px,4.6vw,48px);max-width:22ch}h2{font-size:26px}
.band{padding:clamp(24px,3.5vw,48px) max(5vw,16px)}.in{max-width:1240px;margin:auto}
.lead{max-width:68ch;margin:14px 0 0}
.hero{background:var(--band);color:#04140c}.corr{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:20px;margin-top:22px}.corr b{display:block;font:700 40px/1.1 "Space Grotesk",sans-serif}
.key{display:flex;flex-wrap:wrap;gap:20px;margin:18px 0 0;padding:0;list-style:none}.key li{display:flex;gap:8px;align-items:center}
form{display:flex;flex-wrap:wrap;gap:12px;align-items:end;margin:18px 0}label{display:grid;gap:4px;font-size:14px;color:var(--dim)}
select,input,button{font:inherit;font-size:16px;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:6px;min-height:44px;padding:0 12px}input{width:11em}
:focus-visible{outline:3px solid var(--up);outline-offset:2px}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:15px}th{font-weight:600;text-align:left;font-size:14px;color:var(--dim);vertical-align:bottom}th,td{padding:8px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
.r{text-align:right}tr.thin{color:var(--dim)}.bar{display:flex;height:14px;width:150px;background:var(--mist);overflow:hidden;border-radius:2px}.bar i{display:block}
.c1{background:#9aa5a0}.c2{background:var(--up)}.c3{background:var(--dn)}.c4{background:#7b61c9}.sub{font-size:13px;color:var(--dim)}.up{color:var(--up)}.dn{color:var(--dn)}svg{display:block}.p{display:flex;gap:12px;align-items:center}
.notes{background:var(--mist)}.notes p{max-width:72ch}
</style></head><body>
<div class="band hero"><div class="in"><h1>What a path did in <span style="white-space:nowrap">2010–16</span> says nothing about what it did in <span style="white-space:nowrap">2017–21</span></h1>
<p class="lead">Every ordered path of child candles was listed and its average move measured in both periods. If paths carried a repeating direction, the two periods would agree. A score of 1 is full agreement, 0 is none.</p>
<div class="corr" id="corr"></div></div></div>
<div class="band"><div class="in"><h2>Compare paths side by side</h2>
<ul class="key" id="key"></ul>
<form id="f"><label for="tf">Candle<select id="tf"><option value="4h">4H, children 1H</option><option value="1h" selected>1H, children 15m</option><option value="15m">15m, children 5m</option><option value="5m">5m, children 1m</option></select></label>
<label for="k">Children closed<select id="k"></select></label>
<label for="so">Candle so far<select id="so"><option value="">Any</option><option value="I">Nothing broken</option><option value="H" selected>High broken</option><option value="B">Both broken</option></select></label>
<label for="per">Period<select id="per"><option value="b">2017–21</option><option value="a">2010–16</option></select></label>
<label for="sort">Sort by<select id="sort"><option value="n">Most examples</option><option value="path">Path</option><option value="t_end">Move to candle end</option><option value="fin2">Ends high only</option><option value="fin1">Ends inside</option><option value="nxt2">Next child breaks high only</option></select></label>
<label for="q">Path starts with<input id="q" placeholder="H-I" autocomplete="off"></label></form>
<p class="sub" id="cnt" aria-live="polite">Loading the list…</p>
<div class="scroll"><table><thead><tr><th>Path</th><th class="r">Examples</th><th>How the candle ended<br>real above, coin below</th><th>Next child<br>real above, coin below</th><th class="r">Ticks to next<br>child’s end</th><th class="r">Ticks to<br>candle end</th><th class="r">Same, other<br>period</th></tr></thead><tbody id="tb"></tbody></table></div></div></div>
<div class="band notes"><div class="in"><h2>How to read it</h2>
<p>Each child candle is compared with the candle just before it. The first child is compared with the last child of the previous candle. An equal high or low is not a break.</p>
<p>Up and down mirrors are combined and shown in the version where the high broke first. For the version where the low broke first, swap high and low and flip the sign of the ticks.</p>
<p>“Coin” is the same one-minute data with each bar randomly flipped up or down, averaged over 8 runs. If real and coin match, the path is arithmetic, not behaviour.</p>
<p>Ticks are averages before cost, from the next bar’s open. Cost is about 1.4 ticks. Grey rows have fewer than 100 examples in the chosen period: treat them as noise.</p>
<p>CL front month, June 2010 to December 2021, in-sample. The 4H block from 13:00 Chicago is left out because it has only 3 hours. With hundreds of paths, some will look strong by luck; check the other period.</p></div></div>
<script>{
const $=i=>document.getElementById(i),N={I:'Inside',H:'High only',L:'Low only',B:'Both'},KN={'4h':3,'1h':3,'15m':2,'5m':4};
const box={I:[13,21],H:[5,20],L:[14,29],B:[6,28]};
const pic=p=>`<svg width="${p.length*15+4}" height="34" aria-hidden="true"><path d="M0 10.5H${p.length*15+4}M0 24.5H${p.length*15+4}" stroke="var(--line)" stroke-dasharray="3 3"/>${p.map((c,i)=>`<rect x="${i*15+4}" y="${box[c][0]}" width="9" height="${box[c][1]-box[c][0]}" fill="${{I:'#9aa5a0',H:'var(--up)',L:'var(--dn)',B:'#7b61c9'}[c]}"/>`).join('')}</svg>`;
$('key').innerHTML=Object.keys(N).map(c=>`<li>${pic([c])}<span><b>${c}</b> ${N[c]}</span></li>`).join('');
$('corr').innerHTML=__CORR__.map(([t,v])=>`<div><b>${v.toFixed(2).replace('-','−')}</b>${t} paths</div>`).join('');
let D=[];
const kids=()=>{const v=$('k').value;$('k').innerHTML=Array.from({length:KN[$('tf').value]},(_,i)=>`<option>${i+1}</option>`).join('');$('k').value=v&&v<=KN[$('tf').value]?v:Math.min(3,KN[$('tf').value])};
const bar=(r,m,s)=>`<div class="bar">${[1,2,3,4].map(j=>`<i class="c${j}" style="width:${+r[m+j+s]||0}%"></i>`).join('')}</div>`;
const txt=(r,m,s)=>[1,2,3,4].map(j=>Math.round(+r[m+j+s])).join(' / ');
const cell=(r,m,s)=>r[m+'1'+s]===''?'':`${bar(r,m,s)}<div class="sub">${txt(r,m,s)}</div>${bar(r,m,s+'_coin')}<div class="sub">${txt(r,m,s+'_coin')}</div>`;
const num=(v)=>v===''||v===undefined?'':`<span class="${v>0?'up':'dn'}">${(v>0?'+':'−')+Math.abs(v).toFixed(2)}</span>`;
const draw=()=>{const tf=$('tf').value,k=$('k').value,so=$('so').value,s='_'+$('per').value,o=s=='_a'?'_b':'_a',q=$('q').value.toUpperCase().replace(/[^IHLB]/g,'').split('').join('-'),by=$('sort').value;
const R=D.filter(r=>r.tf==tf&&r.k==k&&(!so||r.so_far==so)&&r.path.startsWith(q));
const key=r=>by=='n'?+r['n'+s]:r[by+s]===''?-1e9:+r[by+s];
R.sort((a,b)=>by=='path'?a.path.localeCompare(b.path):key(b)-key(a));
$('cnt').textContent=`${R.length} paths. Order of the four numbers: inside / high only / low only / both, in %.`;
$('tb').innerHTML=R.map(r=>`<tr class="${+r['n'+s]<100?'thin':''}"><td><div class="p">${pic(r.path.split('-'))}<span>${r.path}<br><span class="sub">so far: ${{I:'nothing broken',H:'high broken',B:'both broken'}[r.so_far]||''}</span></span></div></td><td class="r">${(+r['n'+s]).toLocaleString('en')}</td><td>${cell(r,'fin',s)}</td><td>${cell(r,'nxt',s)}</td>${r.direction=='True'?`<td class="r">${num(r['t_kid'+s])}</td><td class="r">${num(r['t_end'+s])}</td><td class="r">${num(r['t_end'+o])}</td>`:'<td class="sub" colspan="3">no direction: own mirror</td>'}</tr>`).join('')};
$('tf').addEventListener('change',()=>{kids();draw()});for(const i of['k','so','per','sort'])$(i).addEventListener('change',draw);$('q').addEventListener('input',draw);$('f').addEventListener('submit',e=>e.preventDefault());
kids();
fetch('paths.csv').then(r=>{if(!r.ok)throw 0;return r.text()}).then(t=>{const [h,...l]=t.trim().split('\n').map(x=>x.trim().split(','));D=l.map(v=>Object.fromEntries(h.map((c,i)=>[c,/^(tf|path|so_far|direction)$/.test(c)?v[i].replace(/[^\w-]/g,''):v[i]===''?'':+v[i]])));draw()}).catch(()=>{$('cnt').textContent='The list could not load. Reload the page.'});
}</script></body></html>
"""


def main():
    t = pd.read_csv(OUT / "paths.csv")
    cols = ["tf", "k", "so_far", "path", "direction", "n_a", "n_b"]
    cols += [f"{m}_{p}" for m in KEEP for p in "ab"] + [f"{m}_{p}_coin" for m in KEEP[:8] for p in "ab"]
    f = t[t["direction"] & (t["n_a"] >= 100) & (t["n_b"] >= 100)]
    names = {"4h": "4H", "1h": "1H", "15m": "15m", "5m": "5m"}
    corr = [[names[tf], round(float(q["t_end_a"].rank().corr(q["t_end_b"].rank())), 2)] for tf, q in ((x, f[f["tf"] == x]) for x in names)]
    page = OUT / "page"
    page.mkdir(exist_ok=True)
    out = t[cols].copy()
    pct = [c for c in cols if c.startswith(("fin", "nxt"))]
    out[pct] = out[pct].round(1)
    tk = [c for c in cols if c.startswith("t_")]
    out[tk] = out[tk].round(2)
    out.to_csv(page / "paths.csv", index=False)
    (page / "index.html").write_text(HTML.replace("__CORR__", str(corr)))
    print(corr, len(out))


if __name__ == "__main__":
    main()
