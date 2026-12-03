# Independent baseline + checker. Reads only RealData.xlsx, LastSchedule.docx, subset_top5_m80.json. No engine code.
import openpyxl,docx,json,collections,sys
NM=80
sub=json.load(open('subset_top5_m80.json'))
setup={tuple(k.split('>')):v for k,v in sub['setup_min'].items()}
otype={o['id']:o['type'] for o in sub['orders']}
FORB=sub['forbidden_value']
def sched_cost(seqs):
    """seqs: {machine:[order ids in processing order]} -> dict of metrics. Checks eligibility, forbidden, coverage."""
    proc={o['id']:{int(m):v for m,v in o['proc'].items()} for o in sub['orders']}
    prod=0;su=0;forb=0;inelig=0;load={}
    seen=collections.Counter()
    for m,seq in seqs.items():
        L=0;prev=None
        for o in seq:
            seen[o]+=1
            if m not in proc[o]: inelig+=1; continue
            L+=proc[o][m]; prod+=proc[o][m]
            if prev is not None and otype[prev]!=otype[o]:
                s=setup[(otype[prev],otype[o])]
                if s>=FORB: forb+=1
                else: su+=s; L+=s
            prev=o
        load[m]=L
    return dict(production=prod,setup=su,setup_share=su/(prod+su) if prod+su else 0,forbidden=forb,ineligible=inelig,
      makespan=max(load.values()) if load else 0,orders_missing=len([o for o in otype if seen[o]==0]),orders_multi=len([o for o in seen if seen[o]>1]))
def num(x):
    x=x.replace(' ','').replace('\xa0','')
    return float(x.replace(',','')) if '.' in x else float(x.replace(',','.'))
if __name__=='__main__':
    # authors' schedule restricted to subset: rows on machines<80 whose order is in the subset. Row order = INFERENCE for processing order.
    t=docx.Document('LastSchedule.docx').tables[0]
    seqs=collections.defaultdict(list);rows=0;pt=0
    for r in t.rows[1:]:
        m,o,sp,pr=[c.text.strip() for c in r.cells]
        m=int(m);o=int(o)
        if m<NM and o in otype: seqs[m].append(o);rows+=1;pt+=num(pr)
    # authors' rows can repeat an order (splitting); production uses subset proc time per machine, so only setup is comparable here
    pairs=0;chg=0;su=0;forb=0
    for m,seq in seqs.items():
        for a,b in zip(seq,seq[1:]):
            pairs+=1
            if otype[a]!=otype[b]:
                chg+=1;s=setup[(otype[a],otype[b])]
                if s>=FORB: forb+=1
                else: su+=s
    print('authors GA schedule restricted to subset (machines<80, top5 typesettings), row order=INFERENCE')
    print('rows',rows,'sum production time from docx (min)',round(pt),'pairs',pairs,'type changes',chg,'forbidden',forb,'setup min',su,'setup share of (prod+setup)',round(su/(pt+su)*100,2),'%')
