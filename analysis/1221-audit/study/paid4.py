import sys; sys.path.insert(0,"/home/user/audit/work")
import numpy as np, pandas as pd
F=pd.read_pickle("/home/user/audit/work/F7.pkl"); T=pd.read_pickle("/home/user/audit/work/T.pkl")
F["pd"]=np.where(F.su>0,F.pv,1-F.pv); F["edge"]=F.pd-F.askd-.05*F.askd*(1-F.askd)
F["lagx"]=F.ts-F.exch_ts
T["up_buy"]=np.where((T.outcome=="Up")==(T.side.str.upper().str[0]=="B"),1,0)
x=T[(T.ser=="5m")][["start","ts","recv_ms","up_buy","pb","cost"]].copy()
print("trade delay recv-ts*1000", (x.recv_ms-x.ts*1000).describe(percentiles=[.05,.5,.95]).round(0).to_dict())
t=lambda v:v.dropna().mean()/v.dropna().std()*np.sqrt(v.notna().sum()) if v.notna().sum()>2 else 0
gx={k:v.sort_values("ts") for k,v in x.groupby(["start","up_buy"])}
def look(p0,e0,a=15,b=240,lo=.05,hi=.99,T0=0,T1=3):
    m=(F.pd>=p0)&(F.edge>=e0)&(F.askd>=lo)&(F.askd<=hi)&F.secs_left.between(a,b)&F.agree
    X=F[m].sort_values("ts").drop_duplicates("start").copy()
    X["r"]=X.won/X.askd-1-.05*(1-X.askd)
    out=[]
    for r in X.itertuples():
        g=gx.get((r.start,int(r.su>0)))
        if g is None: out.append((np.nan,np.nan,0)); continue
        # trade ts are ~0.75 s late versus the exchange clock: real time = ts-0.75
        tt=g.ts.values-.75; s=r.ts/1000
        k=(tt>=s+T0)&(tt<s+T1); h=g[k]
        if len(h)==0: out.append((np.nan,np.nan,0)); continue
        out.append((np.average(h.pb,weights=h.cost),h.pb.iloc[0],h.cost.sum()))
    X[["pp","pf","pusd"]]=out
    lim=X.pd-e0/2
    X["rp"]=np.where(X.pf<=lim,X.won/X.pf-1-.05*(1-X.pf),np.nan)
    print(f"\np>={p0} edge>={e0} n {len(X)} ask {X.askd.mean():.3f} shown {100*X.r.mean():+.1f}% t{t(X.r):+.1f}")
    print(f"  ts-exch_ts quantiles {X.lagx.quantile([.1,.5,.75,.9]).round(0).tolist()} book_age {X.book_age_ms.quantile([.1,.5,.9]).round(0).tolist()} | all rows lag {F.lagx.quantile([.5,.9]).round(0).tolist()}")
    for nm,mm in (("lag<300",X.lagx<300),("lag 300-1000",X.lagx.between(300,1000)),("lag>1000",X.lagx>1000)):
        print(f"  {nm}: n {mm.sum()} ask {X.askd[mm].mean():.3f} shown {100*X.r[mm].mean():+.1f}% ask+1s {X.ask1[mm].mean():.3f}")
    has=X.pf.notna()
    print(f"  a taker bought the same side within {T0}-{T1}s: {has.sum()} of {len(X)}; first price paid {X.pf.mean():.3f} vs shown {X.askd[has].mean():.3f}; paid<=limit {np.isfinite(X.rp).sum()}: ret {100*X.rp.mean():+.1f}% t{t(X.rp):+.1f}  median usd {X.pusd[has].median():.0f}")
    print(f"  diff paid-shown quantiles {(X.pf-X.askd).quantile([.1,.25,.5,.75,.9]).round(3).tolist()}")
    return X
X=look(.9,.03); look(.85,.05); look(.9,.02); look(.9,.03,T0=0,T1=1.5); look(.9,.03,T0=.15,T1=1.15); 
X.to_pickle("/tmp/vl.pkl")
