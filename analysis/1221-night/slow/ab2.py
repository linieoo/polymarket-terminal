import sys; sys.path.insert(0,"/home/user/audit/slow")
import numpy as np, pandas as pd, slowlib as s, fair, time
from hedge import path, tab
t0=time.time(); F=fair.Fair("BTCUSDT"); T=pd.read_pickle("ab_T.pkl"); T=T[T["T"]<F.ts[-1]+60].copy(); h=np.zeros(len(T)); T=T.reset_index(drop=True)
for m,ix in T.groupby("market").indices.items():
    r=T.iloc[ix[0]]; a=T.ts.values[ix].min(); t,p,g=path(F,a-120,r["T"],r.lo,np.inf); k=np.clip(np.searchsorted(t,T.ts.values[ix],side="right")-1,0,len(t)-1); h[ix]=g[k]
T["hret"]=T.ret-np.where(T.yes,h,-h); T.to_pickle("ab_T2.pkl"); print(round(time.time()-t0,1),"s; sd raw",T.ret.std().round(3),"hedged",T.hret.std().round(3))
E=[-1,-.2,-.1,-.05,-.03,-.02,-.01,0,.01,.02,.03,.05,.1,.2,1]
print("by edge"); print(tab(pd.cut(T.edge,E),T)); X=T[T.edge>.02]
print("edge>2c by time left (min)"); print(tab(pd.cut(X.left,[0,15,60,240,720,1440,2880,5760,20000]),X)); print("edge>2c by price"); print(tab(pd.cut(X.q,[0,.05,.1,.2,.4,.6,.8,.9,.95,1]),X)); print("edge>2c yes/no"); print(tab(X.yes,X)); print("everybody by price"); print(tab(pd.cut(T.q,[0,.02,.05,.1,.2,.4,.6,.8,.9,.95,.98,1]),T))
print("edge>2c by half"); print(tab(np.where(X["T"]<1795600000,"Nov 1-24","Nov 24-Dec 20"),X)); print("edge>2c by week"); print(tab(pd.to_datetime(X["T"],unit="s").dt.isocalendar().week,X))
