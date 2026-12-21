import sys; sys.path.insert(0,"/home/user/audit/work")
import numpy as np, pandas as pd, time
F=pd.read_pickle("/tmp/pr.pkl"); lg=lambda p:np.log(np.clip(p,.005,.995)/(1-np.clip(p,.005,.995)))
# depth measured in money-independent shares over 5 levels; other imbalance shapes
b=F[[f"b{i}s" for i in range(1,6)]].fillna(0).values; a=F[[f"a{i}s" for i in range(1,6)]].fillna(0).values
bp=F[[f"b{i}p" for i in range(1,6)]].values; ap=F[[f"a{i}p" for i in range(1,6)]].values
m=F.m.values[:,None]
for nm,k in (("i2",2),("i3",3),("i5",5)): F[nm]=np.log((b[:,:k].sum(1)+20)/(a[:,:k].sum(1)+20))
wb=np.where(np.isfinite(bp),np.maximum(0,1-(m-bp)/.05),0); wa=np.where(np.isfinite(ap),np.maximum(0,1-(ap-m)/.05),0)
F["iw"]=np.log(((b*wb).sum(1)+20)/((a*wa).sum(1)+20))
X=F[(F.m>.05)&(F.m<.95)].copy()
print("rows",len(X),"windows",X.start.nunique())
for c in ("im1","i2","i3","i5","iw"):
    print(c,"corr with y2,y5,y15,y30,yo:",[round(X[[c,y]].dropna().corr().iloc[0,1],3) for y in ("y2","y5","y15","y30","yo")])
q=pd.qcut(X.i5,[0,.01,.05,.1,.25,.5,.75,.9,.95,.99,1])
print(X.groupby(q,observed=True).agg(n=("y2","size"),w=("start","nunique"),i5=("i5","mean"),m=("m","mean"),sprd=("sprd","mean"),y2=("y2","mean"),y5=("y5","mean"),y15=("y15","mean"),y30=("y30","mean"),yo=("yo","mean"),gap=("gap","mean")).round(4).to_string())
# by period and by time left
for per in ("P1","P2"):
    x=X[X.per==per]; s=np.sign(x.i5); k=x.i5.abs()>=x.i5.abs().quantile(.9)
    print(per,"top 10% |i5|: signed y2,y5,y15,y30,yo (c):",[(100*(s*x[y])[k].mean()).round(2) for y in ("y2","y5","y15","y30","yo")],"n",k.sum(),"windows",x.start[k].nunique())
X["ai"]=X.i5.abs(); X["s"]=np.sign(X.i5); th=X.ai.quantile(.9)
for lo,hi in ((5,30),(30,60),(60,120),(120,180),(180,240),(240,300)):
    x=X[X.secs_left.between(lo,hi)&(X.ai>=th)]; print(f"left {lo}-{hi}: n {len(x)}",[(100*(x.s*x[y]).mean()).round(2) for y in ("y2","y5","y15","y30","yo")])
for lo,hi in ((.05,.2),(.2,.35),(.35,.5),(.5,.65),(.65,.8),(.8,.95)):
    x=X[X.m.between(lo,hi)&(X.ai>=th)]; print(f"mid {lo}-{hi}: n {len(x)}",[(100*(x.s*x[y]).mean()).round(2) for y in ("y2","y5","y15","y30","yo")], "share pointing up",round((x.s>0).mean(),2))
X.to_pickle("/tmp/pr2.pkl")
