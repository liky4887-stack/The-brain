import sys; sys.path.insert(0,'/tmp/brain/benchmarks')
import bsh_run as b, collections
from scipy.optimize import linprog
root,scope,per='/tmp/z16/Dataset',sys.argv[1] if len(sys.argv)>1 else '4M',sys.argv[2] if len(sys.argv)>2 else 'Aug'
d=b.load(root,scope,per); elig,need,T,rep=b.mapping(d); fac=b.build(d,elig,need)
plan=b.solve_window(fac,b.H0,T,1440.0,bucket_time_s=30.0,seq_time_s=8.0)
prod=collections.Counter(); machmin=collections.Counter()
for a in plan.assignments:
    prod[a.sku]+=a.qty; machmin[a.line]+=a.qty*float(d['S'].loc[a.sku,'Cycletime'])/60
req=collections.Counter()
for (c,day),q in need.items(): req[c]+=q
print('component req produced short eligible req_min')
for c in sorted(req,key=lambda c:-(req[c]-prod[c])):
    s=req[c]-prod[c]
    if abs(s)>1: print(c,round(req[c]),round(prod[c]),round(s),elig[c],round(req[c]*float(d['S'].loc[c,'Cycletime'])/60))
print('machine minutes used (production only)',{k:round(v) for k,v in machmin.items()})
items=sorted(req); ms=d['mach']; var=[(c,m) for c in items for m in elig[c]]
cost=lambda c:float(d['S'].loc[c,'Cycletime'])/60
A=[[cost(c) if mm==m else 0 for (c,mm) in var] for m in ms]
Aeq=[[1 if cc==c else 0 for (cc,m) in var] for c in items]
cap=1440.0*T
res=linprog([-1]*len(var),A_ub=A+Aeq,b_ub=[cap]*len(ms)+[req[c] for c in items],bounds=[(0,None)]*len(var))
print('LP max servable units, eligibility+capacity, ignoring due dates and changeovers:',round(-res.fun),'of',round(sum(req.values())))
