"""Lasting certainty: which thresholds, with 3 s of waiting?"""
import numpy as np, pandas as pd
F=pd.read_pickle("/home/user/audit/work/F7.pkl").sort_values(["start","ts"]).reset_index(drop=True); F["age"]=F.ts-F.exch_ts
g=F.groupby("start",sort=False); sg=np.sign(F.zv)
for n in (1,3,4,6):
    mn=g.zv.rolling(n,min_periods=1).min().reset_index(level=0,drop=True); mx=g.zv.rolling(n,min_periods=1).max().reset_index(level=0,drop=True); F[f"zmin{n}"]=np.where(sg>0,mn,-mx)
ok=(F.age<=300).values&F.agree.values; G={k:v for k,v in F.groupby("start")}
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
    print(f"{a}-{b}s {nm:52s} {len(X)}w wrong {int((X.won==0).sum())} ask {X.askd.mean():.3f} {100*v.mean():+.2f}% t {v.mean()/v.std()*len(v)**.5:.1f} total {v.sum():.2f} P1 {v[p=='P1'].sum():.2f} P2 {v[p=='P2'].sum():.2f}",flush=True)
sets={"1.5/1.75/2 from .80":((.7999,.95,1.5),(.95,.98,1.75),(.98,.99,2)),"1.25/1.5/2 from .80":((.7999,.95,1.25),(.95,.98,1.5),(.98,.99,2)),"1.25/1.5/1.75/2 (.80/.90/.95/.98)":((.7999,.90,1.25),(.90,.95,1.5),(.95,.98,1.75),(.98,.99,2)),
 "1/1.25/1.5/2 (.70/.85/.93/.98)":((.6999,.85,1.),(.85,.93,1.25),(.93,.98,1.5),(.98,.99,2)),"1.75/1.75/1.75 from .80":((.7999,.99,1.75),),"1.5 everywhere from .80":((.7999,.99,1.5),),"2/2/2 from .80":((.7999,.99,2.),)}
for a,b in ((10,240),):
    for nm,B in sets.items():
        for n in (1,4,6):
            m=np.zeros(len(F),bool)
            for lo,hi,z in B: m|=((F.askd>lo+1e-9)&(F.askd<=hi+1e-9)&(F[f"zmin{n}"]>=z)).values
            ev(m&ok,a,b,f"{nm} for {n-1} s")
