import json,re,os
el={}
for l in open('/tmp/sens_progress.txt'):
    m=re.match(r'(\w+) (\d+) rc=\d+ (\d+)s',l)
    if m: el[(m[1],m[2])]=int(m[3])
L="03 04 05 06 11 12 13 14 17 19 20 07 08 09".split()
def g(dr,n):
    f=f'{dr}/CLM-{n}.json'
    return json.load(open(f)) if os.path.exists(f) else None
print('inst | base(30s,0.15) short/req | B30 short, wall/elapsed | B50 short, wall/elapsed | chg plan=index? ')
for n in L:
    b=g('/tmp/clmout_v2',n);r=[]
    for dr,k in (('/tmp/sensB30','B30'),('/tmp/sensB50','B50')):
        d=g(dr,n)
        if d is None: r.append('NA');continue
        c=d['checker'];e=el.get((k,n),-1);fl=' CONTAMINATED(frozen)' if e-d['wall_s']>10 else ''
        r.append(f"{c['final_shortfall_units']:.0f} bucket={'opt' if 'successfully' in str(d['bucket']['status']) else 'TL'} {d['wall_s']}/{e}s plan_chg={c['changeover_hours_in_plan']} idx={c['changeover_hours_part_index_order']} over={c['cells_over_capacity']}{fl}")
    c=b['checker']
    print(n,'| base',f"{c['final_shortfall_units']:.0f}/{c['required_units_total']:.0f}",f"bucket={'opt' if 'successfully' in str(b['bucket']['status']) else 'TL'}",'| B30',r[0],'| B50',r[1])
