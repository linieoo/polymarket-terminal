"""Corrected lock rule filled at the ask one second later (limit = what the rule allows), by period."""
import numpy as np, pandas as pd
F=pd.read_pickle("F5.pkl"); F["sec"]=(F.ts//1000).astype(int); F=F.sort_values(["start","ts"]).drop_duplicates(["start","sec"])
F["su"]=np.where(F.zv>=0,1,-1); F["askd"]=np.where(F.zv>=0,F.a1p,1-F.b1p); F["bidd"]=np.where(F.zv>=0,F.b1p,1-F.a1p)
F["asz"]=np.where(F.zv>=0,F.a1s,F.b1s)
F["won"]=(F.up==(F.su>0)).astype(int); F["z"]=F.zv.abs(); F["agree"]=((F.lead>F.K)==(F.zv>0))
g=F.groupby("start")
for k in (1,2,3):
    up=g.a1p.shift(-k); dn=1-g.b1p.shift(-k); F[f"ask{k}"]=np.where(F.su>0,up,dn)
    F[f"dt{k}"]=g.ts.shift(-k)-F.ts
def rule(z0,lo,hi,s0,s1,zmax=99,extra=None):
    m=(F.z>=z0)&(F.z<zmax)&(F.askd>=lo-1e-9)&(F.askd<=hi+1e-9)&F.secs_left.between(s0,s1)&F.agree
    if extra is not None: m&=extra
    return F[m].drop_duplicates("start")
def rep(x,name,hi):
    out=[name]
    for col in ("askd","ask1"):
        y=x if col=="askd" else x[(x.ask1<=hi+1e-9)&(x.dt1<3000)]
        r=y.won/y[col]-1-.05*(1-y[col])
        s=f"{col}: n={len(y)} lost={int((1-y.won).sum())} avg={y[col].mean():.4f} r={100*r.mean():+.2f}%"
        for p in ("P1","P2"):
            q=r[y.per==p]; s+=f" {p} {len(q)}/{int((1-y.won[y.per==p]).sum())} {100*q.mean():+.2f}%"
        out.append(s)
    return " | ".join(out)
for z0,lo,hi,a,b in ((2,.90,.99,20,120),(2,.95,.995,20,120),(2,.97,.999,10,120),(2,.90,.99,10,240),(2.25,.90,.99,20,120),(1.75,.90,.99,20,120),(1.75,.80,.95,20,120),(1.5,.80,.95,20,120),(1.5,.85,.97,20,120),(1.75,.85,.97,20,120),(1.5,.80,.95,10,60),(1.5,.80,.95,20,240)):
    x=rule(z0,lo,hi,a,b); print(rep(x,f"z>={z0} ask {lo}-{hi} {a}-{b}s",hi))
F.to_pickle("F6.pkl")
