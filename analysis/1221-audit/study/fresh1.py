import sys; sys.path.insert(0,"/home/user/audit/work")
import numpy as np, pandas as pd
F=pd.read_pickle("/home/user/audit/work/F7.pkl"); T=pd.read_pickle("/home/user/audit/work/T.pkl")
F["lagx"]=F.ts-F.exch_ts
T["up_buy"]=np.where((T.outcome=="Up")==(T.side.str.upper().str[0]=="B"),1,0)
x=T[(T.ser=="5m")][["start","ts","up_buy","pb","cost"]].copy()
gx={k:(v.ts.values-.75,v.pb.values,v.cost.values) for k,v in x.sort_values("ts").groupby(["start","up_buy"])}
t=lambda v:v.dropna().mean()/v.dropna().std()*np.sqrt(v.notna().sum()) if v.notna().sum()>2 else 0
def show(z0,lo,hi,a,b,mxlag,zmax=99):
    m=(F.z>=z0)&(F.z<zmax)&(F.askd>=lo-1e-9)&(F.askd<=hi+1e-9)&F.secs_left.between(a,b)&F.agree&(F.lagx<=mxlag)
    X=F[m].sort_values("ts").drop_duplicates("start").copy(); X["r"]=X.won/X.askd-1-.05*(1-X.askd)
    pf=[]
    for r in X.itertuples():
        g=gx.get((r.start,int(r.su>0))); s=r.ts/1000
        if g is None: pf.append(np.nan); continue
        k=(g[0]>=s+.1)&(g[0]<s+3)&(g[1]<=hi+1e-9)
        pf.append(g[1][k][0] if k.any() else np.nan)
    X["pf"]=pf; X["rp"]=X.won/X.pf-1-.05*(1-X.pf)
    X["r1"]=np.where((X.ask1<=hi+1e-9)&(X.dt1<3000),X.won/X.ask1-1-.05*(1-X.ask1),np.nan)
    f=lambda c: f"{X[c].notna().sum()}w {int((X.won[X[c].notna()]==0).sum())}L {100*X[c].mean():+.2f}% t{t(X[c]):+.1f} (P1 {100*X[c][X.per=='P1'].mean():+.2f} P2 {100*X[c][X.per=='P2'].mean():+.2f})"
    print(f"z>={z0} {lo}-{hi} {a}-{b}s book<= {mxlag}ms | shown {f('r')} | +1s {f('r1')} | paid in 0.1-3s {f('rp')}")
for r in ((2,.90,.99,20,120),(2,.90,.99,10,240),(1.75,.90,.98,20,240),(2,.97,.999,10,120),(1.25,.60,.90,15,240),(1.5,.60,.90,15,240),(1.5,.70,.90,20,240)):
    for mx in (1e9,1000,300,100): show(*r,mx)
    print()
