"""Does it help to wait until the certainty has lasted n seconds, or to skip buys when the price just jumped?"""
import numpy as np, pandas as pd
F=pd.read_pickle("/home/user/audit/work/F7.pkl").sort_values(["start","ts"]).reset_index(drop=True); F["age"]=F.ts-F.exch_ts
B=((.7999,.95,1.5),(.95,.98,1.75),(.98,.99,2))
F["zs"]=F.zv; g=F.groupby("start",sort=False)
sg=np.sign(F.zv)
for n in (2,3,5,10,20):   # smallest signed z over the last n rows, seen from the current leader's side
    mn=g.zv.rolling(n,min_periods=1).min().reset_index(level=0,drop=True); mx=g.zv.rolling(n,min_periods=1).max().reset_index(level=0,drop=True)
    F[f"zmin{n}"]=np.where(sg>0,mn,-mx)
for n in (5,10,30): F[f"dz{n}"]=(F.zv-g.zv.shift(n))*sg; F[f"mv{n}"]=(F.lead/g.lead.shift(n)-1)*1e4*sg
m0=np.zeros(len(F),bool)
for lo,hi,z in B: m0|=((F.askd>lo+1e-9)&(F.askd<=hi+1e-9)&(F.z>=z)).values
m0&=(F.age<=300).values&F.agree.values
G={k:v for k,v in F.groupby("start")}
def ev(m,a,b,nm):
    X=F[m&F.secs_left.between(a,b).values].drop_duplicates("start"); v=[]
    for r in X.itertuples():
        h=G[r.start]; h=h[(h.ts>r.ts+300)&(h.secs_left>2)]; c=(np.where(r.su>0,h.zv,-h.zv)<-.5); val=float(r.won); run=0
        for j in range(len(h)):
            run=run+1 if c[j] else 0
            if run>=4:
                k=min(j+1,len(h)-1); bid=h.b1p.values[k] if r.su>0 else 1-h.a1p.values[k]; bid=bid if np.isfinite(bid) else 0.; val=bid-.05*bid*(1-bid); break
        v.append(val/r.askd-1-.05*(1-r.askd))
    v=np.array(v); p=X.per.values
    print(f"{a}-{b}s {nm:26s} {len(X)}w wrong {int((X.won==0).sum())} ask {X.askd.mean():.3f} {100*v.mean():+.2f}% t {v.mean()/v.std()*len(v)**.5:.1f} total {v.sum():.2f} P1 {v[p=='P1'].sum():.2f} P2 {v[p=='P2'].sum():.2f}",flush=True)
thr=np.where(F.askd<=.95,1.5,np.where(F.askd<=.98,1.75,2.0))
for a,b in ((20,120),(10,240)):
    ev(m0,a,b,"now")
    for n in (2,3,5,10,20): ev(m0&(F[f"zmin{n}"]>=thr).values,a,b,f"z held {n} s")
    for n in (2,3,5,10): ev(m0&(F[f"zmin{n}"]>=thr-.5).values,a,b,f"z within .5 for {n} s")
    for n,c in ((5,1.0),(10,1.0),(10,1.5),(30,1.5)): ev(m0&~(F[f"dz{n}"]>c).values,a,b,f"no z jump > {c} in {n} s")
