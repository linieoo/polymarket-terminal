"""Last two hours of above/between: underdogs at 3-8c under fair; Sep-Oct (BTC, ETH; five price ages) and Nov-Dec (B3h, one age); held or sold at fair"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from multi import buys; import vexit, oos, hist
O={c:pd.read_pickle(f"oos-n-{c}.pkl") for c in ("btc","eth")}; B=pd.read_pickle("B3h.pkl"); N={c:[B[B.coin==c]] for c in ("btc","eth")}
def f(AA,k,d,nx): return vexit.ev([vexit.sell(A,buys(A,**k),d,nxt=nx) for A in AA])
for nm,k in {"dog .05-.5 5c":dict(q0=.05,q1=.499,m=.05),"dog .15-.5 5c":dict(q0=.15,q1=.499,m=.05),"dog .15-.5 3c":dict(q0=.15,q1=.499,m=.03),"dog .15-.5 8c":dict(q0=.15,q1=.499,m=.08),"both .3-.95 4c":dict(q0=.3,q1=.95,m=.04)}.items():
    for c in ("btc","eth"):
        for per,S in (("Sep-Oct",[O[c][i] for i in (1,3)]),("Nov-Dec",N[c])):
            for en,d,nx in (("hold",9,0),("sell at fair",0,2)):
                try: print(f"{nm:15s} {c} {per} {en:12s}",f(S,dict(gap=0,nmax=1,l0=15,l1=120,**k),d,nx),flush=True)
                except Exception as e: print(nm,c,per,en,"-",str(e)[:60])
