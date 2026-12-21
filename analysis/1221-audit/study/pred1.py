import sys; sys.path.insert(0,"/home/user/audit/work")
import numpy as np, pandas as pd, time
t0=time.time()
F=pd.read_pickle("/home/user/audit/work/F7.pkl")
F["lagx"]=F.ts-F.exch_ts
F=F.sort_values(["start","ts"]).reset_index(drop=True)
F["sprd"]=F.a1p-F.b1p
F["m"]=(F.a1p+F.b1p)/2
F=F[(F.sprd>0)&(F.sprd<=.03)&F.pv.notna()&F.secs_left.between(5,298)].copy()
# per window as-of lookups
def asof(F,dt,cols):
    q=F[["start","ts"]].copy(); q["tt"]=q.ts+dt; q["i"]=np.arange(len(q))
    b=F[["start","ts"]+cols].rename(columns={"ts":"tb"}).sort_values("tb")
    r=pd.merge_asof(q.sort_values("tt"),b,left_on="tt",right_on="tb",by="start",direction="backward",tolerance=2500 if dt<0 else 2500)
    r=r.sort_values("i"); return r[cols].values
lg=lambda p:np.log(np.clip(p,.005,.995)/(1-np.clip(p,.005,.995)))
F["lm"]=lg(F.m); F["lp"]=lg(F.pv); F["gap"]=F.lp-F.lm
cols=["m","lm","lp","lead"]
for d in (1,3,10):
    v=asof(F,-d*1000,cols); F[f"dm{d}"]=F.m-v[:,0]; F[f"dp{d}"]=F.lp-v[:,2]; F[f"dlm{d}"]=F.lm-v[:,1]
for d in (2,5,15,30):
    v=asof(F,d*1000,["m","lagx"]); F[f"y{d}"]=v[:,0]-F.m; F.loc[v[:,1]>1500,f"y{d}"]=np.nan
F["im1"]=np.log((F.b1s+1)/(F.a1s+1)); F["im5"]=np.log((F[[f"b{i}s" for i in range(1,6)]].sum(axis=1)+1)/(F[[f"a{i}s" for i in range(1,6)]].sum(axis=1)+1))
F["yo"]=F.up-F.m
F=F[(F.lagx<300)]
print(len(F),"rows",F.start.nunique(),"windows",round(time.time()-t0,1),"s")
F.to_pickle("/tmp/pr.pkl")
X=F[(F.m>.03)&(F.m<.97)]
feats=["gap","dm1","dm3","dm10","dp1","dp3","dp10","im1","im5"]
def ols(A,y):
    A1=np.column_stack([np.ones(len(A)),A]); return np.linalg.lstsq(A1,y,rcond=None)[0]
for y in ("y2","y5","y15","y30","yo"):
    D=X.dropna(subset=feats+[y]); s=D[feats].std().values
    out=[]
    for a,b in (("P1","P2"),("P2","P1")):
        tr=D[D.per==a]; te=D[D.per==b]; c=ols(tr[feats].values/s,tr[y].values); p=c[0]+te[feats].values/s@c[1:]
        r=np.corrcoef(p,te[y])[0,1]; q=np.quantile(p,[.01,.02,.05,.95,.98,.99])
        o=te[y].values
        out.append(f"{a}->{b}: corr {r:+.3f}, top1% {100*o[p>=q[5]].mean():+.2f}c top2% {100*o[p>=q[4]].mean():+.2f}c top5% {100*o[p>=q[3]].mean():+.2f}c | bot1% {100*o[p<=q[0]].mean():+.2f}c bot5% {100*o[p<=q[2]].mean():+.2f}c")
    c=ols(D[feats].values/s,D[y].values)
    print(y,len(D),"coef per sd (c):",dict(zip(feats,(100*c[1:]).round(2)))); print("   ",out[0]); print("   ",out[1])
