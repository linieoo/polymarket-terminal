"""Daily profit of the calm rules at the bots' own settings in four past-trade tests, for the morning chart -> /tmp/nightchart.json"""
import calm2, oppreal as r, json, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
C=("btc","eth","sol","xrp")
def go(a):
    n,t,k,c=a; o=json.loads("{%s,%s}"%(r.R,r.S[n])); o["only"]=k
    if t in("late","hardest"): o["late"]=1
    if t in("against","hardest"): o["opp"]=r.SP[k][c]
    D,put,nb,_,_=calm2.one((c,o)); return D,put,nb
if __name__=="__main__":
    T=("first","late","against","hardest"); J=[(n,t,k,c) for n in ("v17","v19","v22","v25","v28") for t in T for k in r.SP for c in C]
    with ProcessPoolExecutor(4) as ex: Z=dict(zip(J,ex.map(go,J,chunksize=8)))
    out={}
    for n in ("v17","v19","v22","v25","v28"):
        for t in T:
            D=sum(Z[n,t,k,c][0] for k in r.SP for c in C); put=sum(Z[n,t,k,c][1] for k in r.SP for c in C); nb=sum(Z[n,t,k,c][2] for k in r.SP for c in C); out[f"{n} {t}"]=[round(float(x),2) for x in D.values]; w=D.resample("W").sum(); print(f"{n} {t:8s} {D.mean():+7.1f} a day, up {100*(D>0).mean():3.0f}% of days, worst {D.min():5.0f}, weeks up {(w>0).sum()} of {len(w)}, {nb/95:4.0f} buys ${put/95:5.0f} a day = {100*D.sum()/put:+5.1f}%, total {D.sum():+8.0f}")
    out["days"]=[str(d.date()) for d in D.index]; json.dump(out,open("/tmp/nightchart.json","w"))
