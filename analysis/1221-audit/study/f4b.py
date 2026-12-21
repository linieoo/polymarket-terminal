import numpy as np, pandas as pd
F=pd.read_pickle("/home/user/audit/work/F7.pkl"); F["age"]=F.ts-F.exch_ts
T=pd.read_pickle("/home/user/audit/work/T.pkl"); T["up_buy"]=np.where((T.outcome=="Up")==(T.side.str.upper().str[0]=="B"),1,0)
x=T[(T.ser=="5m")][["start","ts","up_buy","pb"]]; gx={k:(v.ts.values-.75,v.pb.values) for k,v in x.sort_values("ts").groupby(["start","up_buy"])}
F["bp"]=(F.lead/F.K-1)*1e4; F["s"]=np.where(F.bp>0,1,0); F["ask"]=np.where(F.s==1,F.a1p,1-F.b1p); F["w1"]=np.where(F.s==1,F.up,1-F.up); F["pz"]=np.where(F.s==1,F.pv,1-F.pv)
def show(nm,bp,a,b,lo,hi,fresh=300,extra=None):
    m=(F.bp.abs()>=bp)&F.secs_left.between(a,b)&(F.ask>=lo-1e-9)&(F.ask<=hi+1e-9)&(F.age<=fresh)
    if extra is not None: m&=extra
    X=F[m].sort_values("ts").drop_duplicates("start").copy()
    if len(X)<5: print(nm,len(X)); return
    X["r"]=X.w1/X.ask-1-.05*(1-X.ask); pf=[]
    for q in X.itertuples():
        g=gx.get((q.start,int(q.s)))
        if g is None: pf.append(np.nan); continue
        k=(g[0]>=q.ts/1000+.1)&(g[0]<q.ts/1000+3)&(g[1]<=hi+1e-9); pf.append(g[1][k][0] if k.any() else np.nan)
    X["pf"]=pf; X["rp"]=X.w1/X.pf-1-.05*(1-X.pf); t=lambda v:v.dropna().mean()/v.dropna().std()*np.sqrt(v.notna().sum())
    s=f"{nm:34s} {len(X)}w won {X.w1.mean():.3f} model {X.pz.mean():.3f} ask {X.ask.mean():.3f} left {X.secs_left.mean():.0f} {100*X.r.mean():+.1f}% t{t(X.r):.1f}"
    for p in ("P1","P2"): k=X.per==p; s+=f" {p} {k.sum()}w {100*X.r[k].mean():+.1f}%"
    k=X.pf.notna(); s+=f" | paid {k.sum()}w at {X.pf.mean():.3f} (shown {X.ask[k].mean():.3f}) won {X.w1[k].mean():.3f} {100*X.rp.mean():+.1f}% t{t(X.rp):.1f}"; print(s,flush=True)
show("f4e: 5bp 20-60s .60-.90",5,20,60,.60,.90)
show("f4e with stale books too",5,20,60,.60,.90,fresh=10**9)
for bp in (2,3,4,6,8): show(f"{bp}bp 20-60s .60-.90",bp,20,60,.60,.90)
for a,b in ((10,60),(5,30),(20,90),(20,120),(60,120)): show(f"5bp {a}-{b}s .60-.90",5,a,b,.60,.90)
for lo,hi in ((.60,.80),(.70,.90),(.80,.95),(.50,.70)): show(f"5bp 20-60s {lo}-{hi}",5,20,60,lo,hi)
# was the leader's ask higher a few seconds before (a dip)?
F=F.sort_values(["start","ts"]); 
g=F.groupby("start"); F["ask10"]=g.ask.transform(lambda v:v.rolling(10,min_periods=5).max())
dip=(F.ask10-F.ask)
for d in (.03,.06,.10,.15): show(f"5bp 20-60s .60-.90 dip>={d}",5,20,60,.60,.90,extra=dip>=d)
show("5bp 20-60s .60-.90 no dip",5,20,60,.60,.90,extra=dip<.03)
