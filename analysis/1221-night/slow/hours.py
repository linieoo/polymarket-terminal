"""When does the calm rule earn its money? Past trades since 18 November by the hour of the day (New York), v17 and v25 at their live settings"""
import calm2, json, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
R='"new":1,"q0":0.15,"q1":0.95'; S={"v17":'"lam":0,"quiet":0.04,"busy":0.04,"yt":-0.01',"v25":'"lam":1,"quiet":0.02,"busy":0.02,"yt":0'}; X={"first":"","late":',"late":1',"against":',"opp":0.01'}
def go(a):
    n,x,c=a; return calm2.one((c,json.loads("{%s,%s%s}"%(R,S[n],X[x]))))[4]
if __name__=="__main__":
    J=[(n,x,c) for n in S for x in X for c in ("btc","eth","sol","xrp")]
    with ProcessPoolExecutor(4) as ex: Z=dict(zip(J,ex.map(go,J)))
    for n in S:
        for x in X:
            P=pd.DataFrame(sum((Z[n,x,c] for c in ("btc","eth","sol","xrp")),[]),columns=["kind","coin","m","ts","T","left","q","gap","nn","m5","mm","m3","put","pl"]); t=pd.to_datetime(P.ts,unit="s"); P=P[t>="2026-11-18"]; h=pd.to_datetime(P.ts,unit="s",utc=True).dt.tz_convert("America/New_York").dt.hour//3; D=33
            print(n,x," | ".join(f"{3*b:02d}-{3*b+3:02d}h {len(g)/D:3.0f} buys ${g.put.sum()/D:4.0f} {g.pl.sum()/D:+5.1f} ({100*g.pl.sum()/g.put.sum():+.0f}%)" for b,g in P.groupby(h)),flush=True)
