"""Fewer but better paid buys? Price bands on 17-21 Dec (fresh books, exit after 3 s), with the number of times more often wrong each could be before it stops earning"""
import numpy as np, pandas as pd
F=pd.read_pickle("/home/user/audit/work/F7.pkl").sort_values(["start","ts"]).reset_index(drop=True); F["age"]=F.ts-F.exch_ts
g=F.groupby("start",sort=False); sg=np.sign(F.zv); n=4
mn=g.zv.rolling(n,min_periods=1).min().reset_index(level=0,drop=True); mx=g.zv.rolling(n,min_periods=1).max().reset_index(level=0,drop=True); F["zl"]=np.where(sg>0,mn,-mx)
ok=(F.age<=300).values&F.agree.values; G={k:v for k,v in F.groupby("start")}
def ev(B,a,b,nm,col="z"):
    m=np.zeros(len(F),bool)
    for lo,hi,z in B: m|=((F.askd>lo+1e-9)&(F.askd<=hi+1e-9)&(F[col]>=z)).values
    X=F[m&ok&F.secs_left.between(a,b).values].drop_duplicates("start"); v=[]
    for r in X.itertuples():
        h=G[r.start]; h=h[(h.ts>r.ts+300)&(h.secs_left>2)]; c=(np.where(r.su>0,h.zv,-h.zv)<-.5); val=float(r.won); run=0
        for j in range(len(h)):
            run=run+1 if c[j] else 0
            if run>=4:
                k=min(j+1,len(h)-1); bid=h.b1p.values[k] if r.su>0 else 1-h.a1p.values[k]; bid=bid if np.isfinite(bid) else 0.; val=bid-.05*bid*(1-bid); break
        v.append(val/r.askd-1-.05*(1-r.askd))
    v=np.array(v); p=X.per.values; w=(X.won==0).values; gain=v[~w].sum(); loss=-v[w].sum(); 
    print(f"{nm:62s} {len(X)}w {len(X)/4.15:.0f}/day wrong {w.sum()} ask {X.askd.mean():.3f} {100*v.mean():+.2f}% t {v.mean()/v.std()*len(v)**.5:.1f} total {v.sum():.2f} P1 {v[p=='P1'].sum():.2f} P2 {v[p=='P2'].sum():.2f} | could be wrong {gain/max(loss,1e-9):.1f}x as often",flush=True)
V={"now: 1.5<=.95 1.75<=.98 2<=.99":((.7999,.95,1.5),(.95,.98,1.75),(.98,.99,2)),"1.5<=.95":((.7999,.95,1.5),),"1.5<=.95 1.75<=.97":((.7999,.95,1.5),(.95,.97,1.75)),"1.5<=.95 1.75<=.98":((.7999,.95,1.5),(.95,.98,1.75)),"1.5<=.93 1.75<=.96 2<=.975":((.7999,.93,1.5),(.93,.96,1.75),(.96,.975,2)),
 "1.5<=.94 1.75<=.96 2<=.98 2.5<=.99":((.7999,.94,1.5),(.94,.96,1.75),(.96,.98,2),(.98,.99,2.5)),"1.75<=.95":((.7999,.95,1.75),),"1.75<=.96 2<=.98":((.7999,.96,1.75),(.96,.98,2)),"2<=.97":((.7999,.97,2),),"2<=.98":((.7999,.98,2),),"1.75<=.95 2<=.97 2.5<=.98 3<=.99":((.7999,.95,1.75),(.95,.97,2),(.97,.98,2.5),(.98,.99,3))}
for a,b in ((10,240),):
    for nm,B in V.items():
        for col in ("z","zl"): ev(B,a,b,f"{nm}{' held 3 s' if col=='zl' else ''}",col)
