"""Builds ablation/ABLATION.md from pushed raw rows only. ABLATION, not product default."""
import json,glob,statistics as st
from pathlib import Path
H=Path(__file__).resolve().parent.parent
def load(d):
    R={}
    for f in glob.glob(str(d/'S-*.json')):
        if f.endswith('lots.json'):continue
        r=json.load(open(f));R[(r['system'],r['seed'],r['rep'])]=r
    return R
M=load(H/'results');Ab=load(H/'ablation'/'results')
def ok(r):return r is not None and r.get('valid') and r.get('has_plan')
def cost(r):return r['kpis']['proxy_cost']
def scls(r):
    s=str(r.get('status',''))
    if r['system'].startswith('A'):
        return 'optimal' if ('Optimal' in s and 'seq=ok' in s) else 'limit-or-problems'
    return 'limit-or-problems' if ('Time limit' in s or 'FEASIBLE' in s) else 'optimal'
def score(a,x):
    """returns 'tie','win','loss' for arm a vs opponent x (spec item 4), plus flags"""
    if not ok(a) and not ok(x):return 'tie','both no plan'
    if ok(a) and not ok(x):return 'win','opponent no plan'
    if not ok(a):return 'loss','A no plan'
    ca,cx=cost(a),cost(x)
    if abs(ca-cx)/max(abs(ca),abs(cx),1e-12)<=1e-4 and scls(a)==scls(x):return 'tie',''
    if abs(ca-cx)/max(abs(ca),abs(cx),1e-12)<=1e-4:return 'win' if ca<cx else 'loss','status differs (cost equal within tol)'
    return ('win' if ca<cx else 'loss'),('status differs' if scls(a)!=scls(x) else '')
units=[(s,r) for s in range(101,111) for r in (1,2,3)]
L=['# Margin ablation (ABLATION, not product default; SYNTHETIC)','',
'Hypothesis H (untested before this run): the default 15% changeover allowance explains the S-class gap to the baselines. Arm A-m0 = same product call with chg_allowance=0.00 (existing solve_window argument; no product code changed). A-m05 = 0.05, EXPLORATORY, outside the verdict. Reference rows A (0.15), B1, B1s, B2 are the pushed main rows, not rerun. Pairing per (seed, rep); 30 pairs per opponent. Tie: both valid, same status class, relative cost diff <= 1e-4. Status class: for A arms "optimal" = bucket Optimal and seq=ok, else "limit-or-problems"; for baselines "limit-or-problems" = time limit or FEASIBLE.','']
inv=[k for k,r in Ab.items() if not ok(r)]
L+=['## Invalid or missing plans in ablation arms (top)','', 'None.' if not inv else '\n'.join(f'- {k}: {Ab[k].get("validator_problems")}' for k in sorted(inv)),'']
L.append(f'Ablation rows: {len(Ab)} (expected 60). A-m0 rows with seq status other than ok: '+', '.join(f'S-{k[1]} r{k[2]}' for k in sorted(Ab) if k[0]=='A-m0' and 'seq=ok' not in Ab[k]['status'])+'.\n')
for arm in ['A-m0','A-m05','A']:
    L+=[f'## Arm {arm}'+(' (EXPLORATORY, not in verdict)' if arm=='A-m05' else ' (reference, margin 0.15)' if arm=='A' else ' (verdict arm)'),'','| opponent | win | tie | loss | tie-or-win/30 | median gap (n of 30) | A-no-plan | opp-no-plan | both-no-plan | status differs |','|---|---|---|---|---|---|---|---|---|---|']
    for X in ['B1','B1s','B2']:
        w=t=l=0;gaps=[];fl={'A no plan':0,'opponent no plan':0,'both no plan':0,'status differs':0}
        for s,r in units:
            a=(M if arm=='A' else Ab).get((arm,s,r));x=M.get((X,s,r))
            sc,fg=score(a,x)
            w+=sc=='win';t+=sc=='tie';l+=sc=='loss'
            for k in fl:
                if fg.startswith(k):fl[k]+=1
            if ok(a) and ok(x):gaps.append((cost(a)-cost(x))/cost(x))
        med=f'{st.median(gaps)*100:.2f}% (n={len(gaps)})' if gaps else 'n/a (n=0)'
        L.append(f"| {X} | {w} | {t} | {l} | {w+t} | {med} | {fl['A no plan']} | {fl['opponent no plan']} | {fl['both no plan']} | {fl['status differs']} |")
    L.append('')
L+=['## Fraction of gap closed (A-m0 vs A at 0.15), per opponent','Units where A(0.15) is worse than X and all three plans valid: closed = (c_A - c_m0)/(c_A - c_X). Median over those units; units used shown.','','| opponent | median closed | units used | units where A already tie/beat X |','|---|---|---|---|']
for X in ['B1','B1s','B2']:
    v=[];ex=0
    for s,r in units:
        a=M.get(('A',s,r));m=Ab.get(('A-m0',s,r));x=M.get((X,s,r))
        if not(ok(a) and ok(m) and ok(x)):continue
        if cost(a)<=cost(x)*(1+1e-4):ex+=1;continue
        v.append((cost(a)-cost(m))/(cost(a)-cost(x)))
    L.append(f"| {X} | {st.median(v):.3f} | {len(v)} | {ex} |" if v else f'| {X} | n/a | 0 | {ex} |')
# verdict per spec
L+=['','## Verdict by the pre-stated criteria (A-m0 only)','']
for X in ['B1','B1s','B2']:
    w=t=l=0;gaps=[];nn=0
    for s,r in units:
        a=Ab.get(('A-m0',s,r));x=M.get((X,s,r));sc,fg=score(a,x)
        w+=sc=='win';t+=sc=='tie';l+=sc=='loss';nn+=fg=='both no plan'
        if ok(a) and ok(x):gaps.append((cost(a)-cost(x))/cost(x))
    med=st.median(gaps) if gaps else None
    conf=(w+t>=24) and med is not None and med<0.01 and not inv
    kill=(l>=24) or (med is not None and med>0.05)
    v='INCONCLUSIVE (>3 both-no-plan)' if nn>3 else 'CONFIRMED' if conf else 'KILLED (cause stays OPEN)' if kill else 'PARTLY explains'
    L.append(f'- {X}: tie-or-win {w+t}/30, losses {l}/30, median gap {None if med is None else round(med*100,2)}% (n={len(gaps)}) -> {v}')
L+=['','Cause stays OPEN unless the verdict is CONFIRMED by these criteria; even then this run shows only that the margin change closes the gap on these 10 synthetic S instances.']
open(H/'ablation'/'ABLATION.md','w').write('\n'.join(L)+'\n');print('\n'.join(L))
# per-seed measured breakdown (observation only, no cause claimed)
T=['','## Per-seed measured breakdown (rep 1; reps agree on cost in these rows)','','| seed | arm | proxy_cost | backlog_unit_days | setups | B1 cost | B1 backlog |','|---|---|---|---|---|---|---|']
for s in range(101,111):
    b=M[('B1',s,1)]
    for arm in ['A','A-m05','A-m0']:
        a=(M if arm=='A' else Ab)[(arm,s,1)];k=a['kpis']
        T.append(f"| {s} | {arm} | {k['proxy_cost']:.1f} | {k['backlog_unit_days']:.1f} | {k['setups']} | {cost(b):.1f} | {b['kpis']['backlog_unit_days']:.1f} |")
open(H/'ablation'/'ABLATION.md','a').write('\n'.join(T)+'\n');print('\n'.join(T))
