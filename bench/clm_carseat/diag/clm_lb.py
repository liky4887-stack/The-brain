import sys; sys.path.insert(0,'/tmp/brain/benchmarks')
import clm_parse
for n in sys.argv[1:]:
    d=clm_parse.parse(f'/tmp/clsp/CLM-{n}.txt'); J,K,T=d['J'],d['K'],d['T']
    out=[]
    for k in range(K):
        ex=[j for j in range(J) if sum(v>0 for v in d['rate'][j])==1 and d['rate'][j][k]>0]
        hrs=0
        for j in ex:
            req=max([0]+[-d['pos'][j][t] for t in range(T)]); hrs+=req/d['rate'][j][k]
        out.append((k,len(ex),round(hrs,1),d['cap'][k][0]*T))
    print(n,'machine,n exclusive parts,exclusive req hours (no changeover),capacity hours over horizon:',out)
