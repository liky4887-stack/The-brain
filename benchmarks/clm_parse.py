def parse(path):
    rows=[l.split() for l in open(path) if not l.startswith("#") and l.strip()]
    J,K,T=int(rows[0][0]),int(rows[1][0]),int(rows[2][0])
    i=3
    rate=[[float(v) for v in rows[i+j]] for j in range(J)]; i+=J
    chg=[[float(v) for v in rows[i+j]] for j in range(J)]; i+=J
    pos=[[float(v) for v in rows[i+j]] for j in range(J)]; i+=J
    cap=[[float(v) for v in rows[i+k]] for k in range(K)]; i+=K
    pri=[[float(v) for v in rows[i+k]] for k in range(K)] if i<len(rows) else None
    return dict(J=J,K=K,T=T,rate=rate,chg=chg,pos=pos,cap=cap,pri=pri,left=len(rows)-i-(K if pri else 0))
if __name__=="__main__":
    import sys
    for n in ["01","05","10","15","18"]:
        d=parse(f"CLM-{n}.txt"); print(n,d["J"],d["K"],d["T"],"leftover rows",d["left"],"pri",None if d["pri"] is None else (len(d["pri"]),len(d["pri"][0])),"rate dims",len(d["rate"][0]),"cap",d["cap"][0][:6],"cap const?",all(len(set(r))==1 for r in d["cap"]),"chg max",max(map(max,d["chg"])),"parts w/ 2+ machines",sum(1 for r in d["rate"] if sum(v>0 for v in r)>1))
