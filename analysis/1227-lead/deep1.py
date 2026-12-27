import pandas as pd, numpy as np
T=pd.read_pickle("rain.pkl"); T["fb"]=np.where(T.yes==1,T.kb,1-T.ka); T["eb"]=T.fb-T.c-T.fee
G=T[(T.c>.02)&(T.c<.98)&(T.wide<=.1)].sort_values("ts")
def cap(y,usd=20):
    """at most usd a side, never more than was traded"""
    y=y.assign(u=y["size"]*y.c); cum=y.groupby(["k","city","yes"]).u.cumsum(); y["take"]=np.clip(usd-(cum-y.u),0,y.u); y=y[y["take"]>0]; y["pn"]=y["take"]/y.c*y.pnl; return y
days=G.k.nunique()
def show(nm,y):
    if not len(y): print(nm,"nothing"); return
    d=y.groupby("k").pn.sum().reindex(G.k.unique()).fillna(0); print(f"{nm:34s} {len(y):4d} buys ${y['take'].sum()/days:5.1f} a day, profit ${d.mean():+6.1f} a day ({100*y.pn.sum()/y['take'].sum():+.0f}%), t {d.mean()/max(d.std(),1e-9)*days**.5:+.1f}, up {(d>0).sum()}/{days}, paid {np.average(y.c,weights=y['take']):.2f}")
for e in (0,.01,.02,.03,.04,.06): show(f"middle, from {100*e:.0f}c",cap(G[G.e>=e])); show(f"   Kalshi's own bid, from {100*e:.0f}c",cap(G[G.eb>=e]))
B=cap(G[G.e>=.02]); print("\nby side"); [show("yes" if s else "no",B[B.yes==s]) for s in (1,0)]
print("by price"); [show(f"{a}-{b}",B[(B.c>=a)&(B.c<b)]) for a,b in ((0,.1),(.1,.25),(.25,.5),(.5,.75),(.75,.9),(.9,1))]
print("by hour (local, 0 = midnight at the day's start)"); [show(f"{a} to {b}",B[(B.h>=a)&(B.h<b)]) for a,b in ((-24,-12),(-12,-6),(-6,0),(0,6),(6,12),(12,18),(18,24),(24,48))]
print("by city"); 
x=B.groupby("city").agg(n=("pn","size"),usd=("take","sum"),pn=("pn","sum")).sort_values("pn"); print(x.round(0).to_string())
print("without the best two days:",round(B.groupby("k").pn.sum().sort_values()[:-2].sum()/(days-2),1),"without Miami",round(B[B.city!="Miami"].pn.sum()/days,1)); print("days:",B.groupby("k").pn.sum().round(0).to_dict())
