import numpy as np, pandas as pd
T=pd.read_pickle("/tmp/pv_T.pkl"); T["ret"]=T.wb-T.pb-T.fee; T["day"]=pd.to_datetime(T.start,unit="s").dt.strftime("%d")
X=T[(T.z1>0)&(T.pb<.995)]
def f(v):
    w=v["size"]; c=(v.ret*w).groupby(v.start).sum(); return pd.Series(dict(win=v.start.nunique(),k=v.usd.sum()/1e3,paid=np.average(v.pb,weights=w),pcal=np.average(v.pc,weights=w),won=np.average(v.wb,weights=w),ec=100*np.average(v.ec,weights=w),ret=100*np.average(v.ret,weights=w),t=c.mean()/c.std()*len(c)**.5))
print(X.groupby([pd.cut(X.left,[8,20,35,60,120,240]),pd.cut(X.z1,[0,.5,1,1.5,2,3,5])],observed=True).apply(f,include_groups=False).round(3).to_string())
print("by calibrated edge, favourite side, 8-240 s"); X=X[X.left<=240]; print(X.groupby(pd.cut(X.ec,[-1,-.1,-.05,-.02,-.01,0,.01,.02,.03,.05,.1,1]),observed=True).apply(f,include_groups=False).round(3).to_string())
Y=X[X.pb>=.85]; print("price >= .85, by calibrated edge"); print(Y.groupby(pd.cut(Y.ec,[-1,-.05,-.02,-.01,0,.01,.02,.03,.05,1]),observed=True).apply(f,include_groups=False).round(3).to_string())
Y=X[(X.pb>=.85)&(X.ec>=.01)]; print("price >= .85, edge >= 1c by day"); print(Y.groupby("day").apply(f,include_groups=False).round(3).to_string())
U=T[(T.z1<=0)&(T.pb<.6)&(T.left<=240)]; print("the other side (underdog), by calibrated edge"); print(U.groupby(pd.cut(U.ec,[-1,-.1,-.05,-.02,-.01,0,.01,.02,.05,1]),observed=True).apply(f,include_groups=False).round(3).to_string())
