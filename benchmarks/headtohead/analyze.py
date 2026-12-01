"""Builds RESULTS.md from results/*.json only (pushed raw rows)."""
import json,glob,collections,statistics as st
R={}
for f in sorted(glob.glob('results/*.json')):
    if f.endswith('.lots.json'):continue
    r=json.load(open(f));R[(r['cls'],r['seed'],r['system'],r['rep'])]=r
def cost(r):
    return r['kpis']['proxy_cost'] if r.get('valid') and r.get('has_plan') else None
def cat(r):
    if r.get('fallback_row'):
        return 'killed (harness hard kill)' if r.get('killed') else 'exit -9, no row (killed on this machine at 1982 MB, cause not established unless matched to dmesg)'
    if r.get('valid') and r.get('has_plan'):return 'valid plan'
    if r.get('has_plan'):return 'INVALID plan (validator findings)'
    return 'no plan'
out=['# Head-to-head results (SYNTHETIC, generated from results/*.json)','',f'Rows: {len(R)} of 225.','','## 1. Verdicts per system and class (validator first)','','| class | system | rows | valid plan | invalid plan | no plan | killed/-9 |','|---|---|---|---|---|---|---|']
for c in 'SML':
    for s in ['A','A-w1','B1','B1s','B2']:
        rs=[r for k,r in R.items() if k[0]==c and (r['system']==s)]
        if not rs:continue
        cnt=collections.Counter()
        for r in rs:
            x=cat(r);cnt['valid' if x=='valid plan' else 'inv' if x.startswith('INVALID') else 'kill' if x.startswith(('killed','exit')) else 'none']+=1
        out.append(f"| {c} | {s} | {len(rs)} | {cnt['valid']} | {cnt['inv']} | {cnt['none']} | {cnt['kill']} |")
out+=['','## 2. Paired win/tie/loss of A (product default) vs each baseline, per class','Tie: relative proxy_cost difference <= 1e-4. Invalid or no plan loses to a valid plan; two non-plans tie. Lower proxy_cost wins. NOTE: A reserves a 15% changeover allowance that baselines do not (Amendment 4c), which favours the baselines.','','| class | A vs | pairs | A wins | ties | A losses |','|---|---|---|---|---|---|']
def cmp(a,b):
    if a is None and b is None:return 0
    if a is None:return -1
    if b is None:return 1
    if abs(a-b)<=1e-4*max(abs(a),abs(b),1e-12):return 0
    return 1 if a<b else -1
for c in 'SML':
  for s in ['A-w1','B1','B1s','B2']:
    w=t=l=n=0
    for (cc,seed,sys,rep),r in R.items():
        if cc!=c or sys!='A':continue
        o=R.get((c,seed,s,rep))
        if not o:continue
        n+=1;x=cmp(cost(r),cost(o));w+=x==1;t+=x==0;l+=x==-1
    out.append(f"| {c} | {s} | {n} | {w} | {t} | {l} |")
out+=['','## 3. Per-instance table (class, seed, rep, system: category, proxy_cost, wall_s, peak_rss_mb)','']
for k in sorted(R):
    r=R[k];cv=cost(r)
    out.append(f"- {k[0]}-{k[1]} r{k[3]} {k[2]}: {cat(r)}; cost={cv if cv is None else round(cv,3)}; wall={round(r.get('wall_s',0),1)}; rss={r.get('peak_rss_mb')}; status={str(r.get('status'))[:70]}")
open('RESULTS.md','w').write('\n'.join(out)+'\n')
print('\n'.join(out[:50]))
