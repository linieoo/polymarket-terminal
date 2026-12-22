"""What the past-trade tests say for the same hours of the night (04:33-10:33 UTC) as tonight's tape, since 18 November"""
import calm2, json, sys, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
R='"new":1,"q0":0.15,"q1":0.95'
S={"v17":'"lam":0,"quiet":0.04,"busy":0.04,"yt":-0.01',"v19":'"lam":0.5,"quiet":0.03,"busy":0.03,"yt":-0.01',"v25":'"lam":1,"quiet":0.02,"busy":0.02,"yt":0'}; X={"first":"","late":',"late":1',"against":',"opp":0.01',"against+3c":',"opp":0.03'}
def go(a):
    n,x=a; o=json.loads("{%s,%s%s}"%(R,S[n],X[x])); rec=[]
    for c in ("btc","eth","sol","xrp"): rec+=calm2.one((c,o))[4]
    P=pd.DataFrame(rec,columns=["kind","coin","m","ts","T","left","q","gap","nn","m5","mm","m3","put","pl"]); t=pd.to_datetime(P.ts,unit="s"); P=P[t>="2026-11-18"]; t=pd.to_datetime(P.ts,unit="s"); h=t.dt.hour+t.dt.minute/60; N=P[(h>=4.55)&(h<10.55)]; d=N.groupby(t[N.index].dt.date).pl.sum(); return a,len(N)/33,N.put.sum()/33,N.pl.sum()/33,d.std(),len(P)/33,P.put.sum()/33,P.pl.sum()/33,{k:(round(len(g)/33,1),round(g.put.sum()/33),round(g.pl.sum()/33,1)) for k,g in N.groupby("kind")}
if __name__=="__main__":
    with ProcessPoolExecutor(4) as ex:
        for a,n,u,p,sd,n2,u2,p2,k in ex.map(go,[(n,x) for n in S for x in X]): print(f"{a[0]} {a[1]:11s} these six hours: {n:5.1f} buys ${u:5.0f} {p:+6.1f} (sd {sd:.0f}) = {100*p/u:+.1f}% | whole day {n2:5.1f} ${u2:5.0f} {p2:+6.1f} | {k}",flush=True)
