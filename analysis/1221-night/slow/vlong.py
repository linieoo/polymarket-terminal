"""Either side 3-6c under fair, sold at fair, earlier than the last three hours: above/between (Nov-Dec, wslowA2 has every trade with a fair price 2 s old) and 4-hour windows"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from multi import buys; import vexit
A=pd.read_pickle("wslowA2.pkl"); A=A[A.kind.isin(["above","between"])] if "kind" in A else A; A["T"]=A["T"].astype(int); print(A.kind.value_counts().to_dict(),A.coin.value_counts().to_dict())
for (a,b) in ((180,720),(720,1440),(1440,4320),(4320,10100)):
    for nm,k in (("both .3-.95 4c",dict(q0=.3,q1=.95,m=.04)),("fav .6-.95 3c",dict(q0=.6,q1=.95,m=.03)),("dog .1-.5 5c",dict(q0=.1,q1=.499,m=.05))):
        P=buys(A,gap=3600,nmax=3,l0=a,l1=b,**k)
        if len(P)<30: print(a//60,b//60,nm,len(P)); continue
        for en,d,nx in (("hold",9,0),("sell at fair",0,10),("sell at fair+1c",.01,10)):
            print(f"{a//60:3d}-{b//60:3d} h {nm:15s} {en:15s}",vexit.ev([vexit.sell(A,P,d,nxt=nx,wait=30)]),flush=True)
