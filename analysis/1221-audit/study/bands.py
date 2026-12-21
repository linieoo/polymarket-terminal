import numpy as np, pandas as pd, itertools
F=pd.read_pickle("/home/user/audit/work/F7.pkl"); F["lagx"]=F.ts-F.exch_ts
T=pd.read_pickle("/home/user/audit/work/T.pkl"); T["up_buy"]=np.where((T.outcome=="Up")==(T.side.str.upper().str[0]=="B"),1,0)
x=T[(T.ser=="5m")][["start","ts","up_buy","pb"]]; gx={k:(v.ts.values-.75,v.pb.values) for k,v in x.sort_values("ts").groupby(["start","up_buy"])}
f=F[(F.lagx<=300)&F.agree].sort_values("ts")
def rule(bands,a,b,exitz=False):
    m=np.zeros(len(f),bool)
    for lo,hi,z in bands: m|=((f.askd>lo+1e-9)&(f.askd<=hi+1e-9)&(f.z>=z)).values
    m&=f.secs_left.between(a,b).values
    X=f[m].drop_duplicates("start").copy(); X["lim"]=[max(h for l,h,z in bands if zz>=z) for zz in X.z]
    c="x-0.5" if exitz else "won"
    X["r"]=X[c]/X.askd-1-.05*(1-X.askd)
    pf=[]
    for q in X.itertuples():
        g=gx.get((q.start,int(q.su>0)))
        if g is None: pf.append(np.nan); continue
        k=(g[0]>=q.ts/1000+.1)&(g[0]<q.ts/1000+3)&(g[1]<=q.lim+1e-9); pf.append(g[1][k][0] if k.any() else np.nan)
    X["pf"]=pf; X["rp"]=X[c]/X.pf-1-.05*(1-X.pf)
    return X
t=lambda v:v.dropna().mean()/v.dropna().std()*np.sqrt(v.notna().sum()) if v.notna().sum()>2 else 0
def show(nm,bands,a,b):
    X=rule(bands,a,b); Xe=rule(bands,a,b,True); s=f"{nm:46s} {a}-{b}s: {len(X)}w {int((X.won==0).sum())}L ask {X.askd.mean():.3f} {100*X.r.mean():+.2f}% t{t(X.r):.1f} total {X.r.sum():.2f} | with exit {100*Xe.r.mean():+.2f}% total {Xe.r.sum():.2f}"
    for p in ("P1","P2"): s+=f" {p} {100*Xe.r[X.per==p].mean():+.2f}"
    k=X.rp.notna(); s+=f" | paid {k.sum()}w {int((X.won[k]==0).sum())}L {100*Xe.rp.mean():+.2f}% total {Xe.rp.sum():.2f}"
    print(s,flush=True)
for a,b in ((20,120),(10,240)):
    show("g1: z2 .90-.99",((.8999,.99,2),),a,b)
    show("z1.75 .90-.98",((.8999,.98,1.75),),a,b)
    show("z1.75 .90-.98, z2 .98-.99",((.8999,.98,1.75),(.98,.99,2)),a,b)
    show("z1.5 .90-.95, z1.75 -.98, z2 -.99",((.8999,.95,1.5),(.95,.98,1.75),(.98,.99,2)),a,b)
    show("z1.5 .80-.95, z1.75 -.98, z2 -.99",((.7999,.95,1.5),(.95,.98,1.75),(.98,.99,2)),a,b)
    show("z1.25 .80-.90, 1.5 -.95, 1.75 -.98, 2 -.99",((.7999,.90,1.25),(.90,.95,1.5),(.95,.98,1.75),(.98,.99,2)),a,b)
    show("z1.5 .80-.95",((.7999,.95,1.5),),a,b)
    show("z1.5 .80-.95, z1.75 -.97",((.7999,.95,1.5),(.95,.97,1.75)),a,b)
