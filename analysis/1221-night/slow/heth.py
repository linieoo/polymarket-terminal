"""v6's rule (either side .3-.9, 4c, five buys 5 minutes apart, sold at fair) on one coin's old hourly windows: heth.py eth"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from vsize import buys; import vexit; from hexit4 import ev
c=sys.argv[1]; A5=pd.read_pickle(f"oos-h-{c}.pkl"); B=dict(gap=300,nmax=5,l0=4,l1=50,q0=.3,q1=.9,m=.04)
for nm,k in {"either 4c":{},"either 3c":dict(m=.03),"either 6c":dict(m=.06),"fav 3c":dict(q0=.5,q1=.98,m=.03)}.items():
    for a,i in ((1,1),(3,3),(5,4)): P=buys(A5[i],**{**B,**k}); print(f"{nm:10s} price {a} s old: sold",ev([vexit.sell(A5[i],P,0.,nxt=2,minl=1.)]),"| held",ev([vexit.sell(A5[i],P,9,nxt=0)]),flush=True)
A=A5[3]; g=A[(A.edge>=.04)&(A.q>=.3)&(A.q<=.9)&(A.left>=4)&(A.left<=50)]; print("takers' money $",round((g.q*g["size"]).sum()/((A["T"].max()-A["T"].min())/86400)),"a day")
P=buys(A5[1],**B); R=vexit.sell(A5[1],P,0.,nxt=2,minl=1.); R["m"]=pd.to_datetime(R.ts,unit="s").dt.month; y=R.pnl/R.q; x=R.h/R.q; b=np.linalg.lstsq(np.c_[np.ones(len(x)),x],y,rcond=None)[0][1]; print((100*(y-b*x)).groupby(R.m).agg(["mean","size"]).round(1).to_dict("index"))
