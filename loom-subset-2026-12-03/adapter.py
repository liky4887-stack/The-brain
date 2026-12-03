import openpyxl,json,collections
wb=openpyxl.load_workbook('RealData.xlsx',read_only=True,data_only=True)
rows=lambda n:[list(r) for r in wb[n].iter_rows(values_only=True)]
o=rows('OrderTypesetting_NumberofSplitt'); hdr=o[5]
types=hdr[1:]; order_type={}; splits={}
for r in o[6:]:
    if r[0] is None: continue
    for j,v in enumerate(r[1:]):
        if v is not None: order_type[r[0]]=types[j]; splits[r[0]]=v
s=rows('SetupTimeBetweenTypeseetings'); st=s[4][2:]
setup={}  # (from,to)
for r in s[5:]:
    if r[1] is None: continue
    for j,v in enumerate(r[2:2+len(st)]):
        if v is not None: setup[(st[j],r[1])]=v
p=rows('ProcessingTimes'); mids=p[5][1:]
proc={}
for r in p[6:]:
    if r[0] is None: continue
    for j,v in enumerate(r[1:]):
        if v is not None and mids[j] is not None: proc[(r[0],mids[j])]=v
cnt=collections.Counter(order_type.values())
top5=[t for t,_ in cnt.most_common(5)]
import sys
NM=int(sys.argv[1]) if len(sys.argv)>1 else 80
M=list(range(NM))
orders=sorted(k for k,t in order_type.items() if t in top5 and any((k,m) in proc for m in M))
best=sum(min(proc[(k,m)] for m in M if (k,m) in proc) for k in orders)
print('top5',[(t,cnt[t]) for t in top5],'orders',len(orders),'sum best proc',best)
print('lower bound makespan',best/len(M))
json.dump({'label':'real-derived, origin by authors description; figshare 4982237 CC BY 4.0','machines':M,
 'orders':[{'id':k,'type':order_type[k],'splits':splits[k],'proc':{m:proc[(k,m)] for m in M if (k,m) in proc}} for k in orders],
 'setup_min':{f'{a}>{b}':v for (a,b),v in setup.items() if a in top5 and b in top5},'forbidden_value':100000},open('subset_top5_m%d.json'%NM,'w'))
