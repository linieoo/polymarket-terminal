import numpy as np, pandas as pd
import fair01 as f1
R=pd.read_pickle("R.pkl"); R=R[(R.len==300)&R.agree&R.left.between(10,240)].copy(); R["sec"]=(R.start+300-R.left).astype(int)
x=f1.x; n=f1.n; lx=f1.lx; s0=f1.s0
def rv(k,w,mp=.3):
    d=np.full(n,np.nan); d[k:]=(lx[k:]-lx[:-k])**2/k
    return pd.Series(d).rolling(w,min_periods=int(w*mp)).mean().ffill(limit=30).values
r60=rv(1,60); r300=rv(10,300); r5400=rv(10,5400)
d10=np.full(n,np.nan); d10[10:]=np.abs(lx[10:]-lx[:-10]); sd10=np.sqrt(10*rv(10,1800))
jump=pd.Series((d10>4*sd10).astype(float)).rolling(3600,min_periods=600).sum().values   # seconds inside a 4-sd ten-second move, last hour
mx=pd.Series(d10/sd10).rolling(1800,min_periods=600).max().values
i=np.clip(R.sec.values-s0-2,0,n-1)
for k,v in dict(r60=r60,r300=r300,r5400=r5400,jump=jump,mx=mx).items(): R[k]=v[i]
R["fs"]=np.log(R.r60/R.r5400*2.7); R["ms"]=np.log(R.r300/R.r5400); R["hr"]=(R.sec//3600)%24; R["dow"]=pd.to_datetime(R.sec,unit="s").dt.dayofweek
R["lost"]=((R.zv>0)!=R.up).astype(int)
for z0 in (1.75,2,2.25):
    X=R[R.zv.abs()>=z0].drop_duplicates("start"); L=X[X.lost==1]
    print(f"z>={z0}: {len(L)}/{len(X)} lost; expected from t5 tail:",round((1-f1.t5(X.zv.abs())).sum(),1))
    if z0==2: print(L.assign(t=pd.to_datetime(L.sec,unit='s'))[["t","left","zv","d","fin","jump","mx","fs","ms","r5400"]].round(4).to_string())
X=R[R.zv.abs()>=1.75].drop_duplicates("start")
for c in ("fs","ms","mx","jump","left","r5400"):
    q=pd.qcut(X[c],4,duplicates="drop"); g=X.groupby(q,observed=True).lost.agg(["size","sum","mean"]); print(c, [(str(i),int(r["size"]),int(r["sum"])) for i,r in g.iterrows()])
X["ad"]=X.d.abs(); q=pd.cut(X.ad,[0,10,15,20,30,50,1000]); print("dollars",X.groupby(q,observed=True).lost.agg(["size","sum"]).T.to_string())
print("weekend",X.groupby(X.dow>=5).lost.agg(["size","sum"]).T.to_string()); print("hour",X.groupby(X.hr//4).lost.agg(["size","sum"]).T.to_string())
