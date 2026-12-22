"""Resting bids in the hourly markets at 1 s old prices: which margin, which exit, which minutes (trades only, no snipers: that is the case if the exchange's hold protects us)"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import rest3; from rest2 import fills,out
D=rest3.data(1); tot={}
for nm in ("BTC hourly new","SOL hourly new","BTC strikes","ETH strikes"):
    A=D[nm](); days=(A["T"].max()-A["T"].min())/86400+1
    for m in (.04,.06,.08):
        P=fills(A,m,4,cap=20.,nmax=10); w=P.u/P.q; o=[]
        for y in (0.,.03,.06):
            x,h=out(A,P,"limit",y); d=pd.DataFrame(dict(T=P["T"],r=x*w,f=(x-.9*h)*w)); t=d.groupby("T").f.sum(); dd=d.groupby(d["T"]//86400).r.sum(); o.append(f"+{100*y:.0f}c: ${d.f.sum()/days:+5.1f} (t {t.mean()/t.std()*len(t)**.5:+.1f}) raw {d.r.sum()/days:+5.1f} sd {dd.std():.0f}")
        far=(P.left>=25); x,h=out(A,P,"limit",.03); f=(x-.9*h)*w; print(f"{nm:15s} {100*m:.0f}c under, {len(P)/days:5.1f} fills ${P.u.sum()/days:5.0f}/day | sale at fair "+" | ".join(o)+f" | 25+ min left {100*f[far].sum()/P.u[far].sum():+.1f}%, later {100*f[~far].sum()/P.u[~far].sum():+.1f}%",flush=True)
