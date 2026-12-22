"""v5 (both sides, 4c, 15-175 min, 5 buys 10 min apart, sold at fair): older Bitcoin prices, slower sales, by month, by coin, by price"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from vdog import O,N; from multi import buys; import vexit
K=dict(q0=.3,q1=.95,m=.04,gap=600,nmax=5,l0=15,l1=175)
for age,i in ((0,0),(1,1),(3,3),(5,4)):
    for nx in (2,15): print(f"Sep-Oct, price {age} s old, sale {nx} s later:",vexit.ev([pd.concat([vexit.sell(O[c][i],buys(O[c][i],**K),0.,nxt=nx) for c in ("btc","eth")])]),flush=True)
A=[pd.concat([vexit.sell(O[c][i],buys(O[c][i],**K),0.,nxt=2).assign(coin=c) for c in ("btc","eth")]) for i in (1,3)]; B=[pd.concat([vexit.sell(N[c][0],buys(N[c][0],**K),0.,nxt=2).assign(coin=c) for c in ("btc","eth")])]*2; P=[pd.concat([a,b]) for a,b in zip(A,B)]
for nm,f in {"fav":lambda x:x.q>=.5,"dog":lambda x:x.q<.5,"15-60 min":lambda x:(x["T"]-x.ts)<3600,"60-120":lambda x:((x["T"]-x.ts)>=3600)&((x["T"]-x.ts)<7200),"120-175":lambda x:(x["T"]-x.ts)>=7200}.items(): print(f"{nm:10s}",vexit.ev([p[f(p)] for p in P]))
for m in (9,10,11,12): print("month",m,vexit.ev([p[pd.to_datetime(p["T"],unit="s").dt.month==m] for p in P]))
