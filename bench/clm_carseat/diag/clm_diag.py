import sys; sys.path.insert(0,'/tmp/brain/benchmarks'); sys.path.insert(0,'/tmp/brain')
import clm_parse, clm_run as R
from clm_run import *
for n in sys.argv[1:]:
    d=clm_parse.parse(f'/tmp/clsp/CLM-{n}.txt'); fac,nreq=R.build(d)
    plan=solve_window(fac,H0,d['T'],d['cap'][0][0]*60.0,bucket_time_s=30.0,seq_time_s=8.0)
    J,T=d['J'],d['T']; prod=[0.0]*J
    for a in plan.assignments: prod[int(a.sku[1:])]+=a.qty
    print('CLM',n,'problems',list(plan.problems)[:3])
    tot=0
    for j in range(J):
        req=max([0]+[-d['pos'][j][t] for t in range(T)]); sh=max(0,req-prod[j]); tot+=sh
        if sh>1e-6: print(' part',j,'req',req,'prod',round(prod[j],1),'short',round(sh,1),'pos',d['pos'][j],'rate',d['rate'][j])
    print(' total short',round(tot,1))
