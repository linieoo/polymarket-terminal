"""Where the far-ahead rule earns: by market, coin, hours left, price, week. far4.py '{options}'"""
import sys, json; import numpy as np, pandas as pd, far3
from concurrent.futures import ProcessPoolExecutor
def tag(a):
    k,c,o=a; return far3.one(k,c,o)
if __name__=="__main__":
    base=json.loads(sys.argv[1]) if len(sys.argv)>1 else {}
    J=[(k,c,{**base,"h0":a,"h1":b,**x}) for k,H in (("above",((3,12),(12,24),(24,48),(48,170))),("between",((3,12),(12,48),(48,170))),("hit",((0,12),(12,24),(24,72),(72,170),(170,2000)))) for c in ("btc","eth") for a,b in H for x in ({"late":1},{"opp":1})]
    with ProcessPoolExecutor(4) as ex: R=list(ex.map(tag,J))
    rows=[]
    for (k,c,o),P in zip(J,R): e=P.groupby("ev").hed.sum(); rows.append(dict(kind=k,coin=c,h=f"{o['h0']}-{o['h1']}",mode="late" if "late" in o else "opp",buys=(P.put>0).sum()/51,put=P.put.sum()/51,raw=P.raw.sum()/51,hed=P.hed.sum()/51,pct=100*P.hed.sum()/max(P.put.sum(),1),t=e.sum()/max((e**2).sum()**.5,1e-9)))
    D=pd.DataFrame(rows); print(D.pivot_table(index=["kind","coin","h"],columns="mode",values=["buys","raw","hed","pct","t"],sort=False).round(1).to_string())
    for m in ("late","opp"):
        P=pd.concat([p for (k,c,o),p in zip(J,R) if m in o]); w=((P.ts-pd.Timestamp("2026-10-31").timestamp())//(7*86400)).astype(int); g=P.groupby([w,P.kind=="hit"])[["put","raw","hed"]].sum().unstack(); print(m,"by week, noon | hit: plain",g["raw"].round(0).values.tolist()); print("   hedged",g["hed"].round(0).values.tolist())
