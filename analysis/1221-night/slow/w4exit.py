"""4-hour windows and Ether's hourly windows with the early sale (18 Nov - 20 Dec)"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from multi import buys; import vexit
for f in ("w4-1h-btc","w4-1h-eth","w4-4h-btc","w4-4h-eth"):
    A=pd.read_pickle(f+".pkl"); A=A if isinstance(A,list) else [A]; a=A[0]; a["T"]=a["T"].astype(int); print(f,len(A),"tables",len(a),"trades",a.market.nunique(),"windows, left",a.left.min().round(1),a.left.max().round(1),"$",round((a.q*a["size"]).sum()))
    L=(4,50) if "1h" in f else (8,220)
    for nm,k in (("fav 3c",dict(q0=.5,q1=.98,m=.03)),("both .3-.9 4c",dict(q0=.3,q1=.9,m=.04)),("both .3-.9 5c",dict(q0=.3,q1=.9,m=.05)),("both .3-.9 7c",dict(q0=.3,q1=.9,m=.07))):
        for en,d,nx in (("hold",9,0),("sell at fair",0,2)):
            P=[buys(x,gap=300,nmax=5,l0=L[0],l1=L[1],**k) for x in A]
            if len(P[0])>=30: print(f"  {nm:14s} {en:12s}",vexit.ev([vexit.sell(x,p,d,nxt=nx) for x,p in zip(A,P)]),flush=True)
