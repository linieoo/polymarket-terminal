import pandas as pd, numpy as np, datetime as dt
Z=pd.read_pickle("gas.pkl").sort_values("ts"); print(list(Z.columns)); G=Z[(Z.c>.02)&(Z.c<.98)]; days=G.k.nunique()
def cap(y,usd=20):
    y=y.assign(u=y["size"]*y.c); cum=y.groupby(["k","l","yes"]).u.cumsum(); y["take"]=np.clip(usd-(cum-y.u),0,y.u); y=y[y["take"]>0]; y["pn"]=y["take"]/y.c*y.pnl; return y
def show(nm,y):
    if not len(y): print(nm,"nothing"); return
    d=y.groupby("k").pn.sum().reindex(G.k.unique()).fillna(0); print(f"{nm:34s} {len(y):4d} buys ${y['take'].sum()/days:5.1f} a day, profit $ {d.mean():+6.1f} a day ({100*y.pn.sum()/y['take'].sum():+.0f}%), t {d.mean()/max(d.std(),1e-9)*days**.5:+.1f}, up {(d>0).sum()}/{days}, paid {np.average(y.c,weights=y['take']):.2f}")
for e in (0,.01,.02,.03,.04,.06,.08): show(f"from {100*e:.0f}c",cap(G[G.e>=e]))
B=cap(G[G.e>=.03]); [show("yes" if s else "no",B[B.yes==s]) for s in (1,0)]
print("by price"); [show(f"{a}-{b}",B[(B.c>=a)&(B.c<b)]) for a,b in ((0,.1),(.1,.25),(.25,.5),(.5,.75),(.75,.9),(.9,1))]
B["left"]=(B.close-B.ts)/3600; print("hours before Kalshi closes (04:59 UTC)"); [show(f"{a} to {b}",B[(B.left>=a)&(B.left<b)]) for a,b in ((0,2),(2,4),(4,6),(6,9),(9,14),(14,48))]
print("by Kalshi's widest spread",G.wide.describe().round(3).to_dict()); [show(f"{a} to {b}",B[(B.wide>=a)&(B.wide<b)]) for a,b in ((0,.03),(.03,.06),(.06,.12),(.12,1))]
print({k:round(v) for k,v in B.groupby("k").pn.sum().items()})
