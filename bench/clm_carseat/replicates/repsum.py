import json,re,os,statistics as st
el={}
for l in open('/tmp/rep_progress.txt'):
    m=re.match(r'(\w+) r(\d) (\d+) rc=\d+ (\d+)s',l)
    if m: el[(m[1],m[2],m[3])]=int(m[4])
L="03 04 05 06 11 12 13 14 17 19 20".split()
inv=[]
def vals(k,n):
    out=[];ch=[]
    r0={'base':'/tmp/clmout_v2','b30':'/tmp/sensB30'}[k]
    runs=[('r0',f'{r0}/CLM-{n}.json')]+[(f'r{r}',f'/tmp/rep/{k}_r{r}/CLM-{n}.json') for r in (1,2,3)]
    for r,f in runs:
        if not os.path.exists(f): continue
        d=json.load(open(f));e=el.get((k,r[1],n))
        if e is not None and e-d['wall_s']>10: inv.append((k,r,n));continue
        out.append(d['checker']['final_shortfall_units']);ch.append(d['checker']['changeover_hours_in_plan'])
    return out,ch
print('inst | BASE n min/med/max | B30 n min/med/max | ranges overlap? | plan chg h base med / b30 med')
for n in L:
    b,bc=vals('base',n);a,ac=vals('b30',n)
    f=lambda v:f"{len(v)} {min(v):.0f}/{st.median(v):.0f}/{max(v):.0f}" if v else 'NA'
    ov='NO (B30 below base)' if a and b and max(a)<min(b) else ('NO (B30 above base)' if a and b and min(a)>max(b) else 'YES')
    print(n,'|',f(b),'|',f(a),'|',ov,'|',round(st.median(bc),1) if bc else '',round(st.median(ac),1) if ac else '')
print('invalid:',inv)
