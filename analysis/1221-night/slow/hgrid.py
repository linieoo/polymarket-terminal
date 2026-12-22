import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, vexit, warnings; warnings.filterwarnings("ignore")
from vsize import buys
c=sys.argv[1]; A5=pd.read_pickle(f"hs-{c}.pkl"); base=dict(gap=300,nmax=5,l0=4,l1=110,q0=.3,q1=.95,m=.04)
def go(nm,d=0.,nx=2,ages=(1,3,5),**k):
    kk={**base,**k}; o=[]
    for a in ages:
        A=A5[{0:0,1:1,2:2,3:3,5:4}[a]]; o.append(vexit.sell(A,buys(A,**kk),d,nxt=nx,minl=1.))
    try: print(f"{nm:34s}",vexit.ev(o),flush=True)
    except Exception as e: print(nm,repr(e)[:60])
go("4c base")
for a,b in ((0,.01),(.01,.02),(.02,.03),(.03,.04)): go(f"gap {100*a:.0f}-{100*b:.0f}c only",m=a,mx=b)
go("2c",m=.02); go("3c",m=.03); go("5c",m=.05)
go("last 1-4 min 4c",l0=1,l1=4); go("last 1-4 min 2c",l0=1,l1=4,m=.02); go("last 2-10 min 4c",l0=2,l1=10)
go("underdogs .05-.3 4c",q0=.05,q1=.299); go("underdogs .05-.3 3c",q0=.05,q1=.299,m=.03); go("favs .95-.99 1c",q0=.95,q1=.99,m=.01)
go("10 buys / 1 min",gap=60,nmax=10); go("one buy",nmax=1); go("20 buys / 30 s",gap=30,nmax=20)
go("sell at fair-1c",d=-.01); go("sell at fair-2c",d=-.02); go("sell at fair+2c",d=.02); go("hold",d=9,nx=0)
