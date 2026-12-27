"""how late may we come?  a) Kalshi's price is known only D seconds later  b) we buy only from X minutes after the first cheap trade of a side on"""
import pandas as pd,numpy as np
def get(f):
    A=pd.read_pickle(f); A=A[(A.c>.02)&(A.c<.98)&A.won.notna()&(A.ts<A.close)].copy(); return A[A.high-A.low<=.1]
def cap(y,usd=20.):
    y=y.sort_values("ts"); y=y.assign(u=y["size"]*y.c); cum=y.groupby(["slug","l","yes"]).u.cumsum(); y["take"]=np.clip(usd-(cum-y.u),0,y.u); y=y[y["take"]>0].copy(); y["pn"]=y["take"]/y.c*y.pnl; return y
def line(b,ev):
    d=b.groupby("k").pn.sum().reindex(ev).fillna(0); n=len(ev); return f"{len(b):5d} buys ${b['take'].sum()/n:6.1f} an event, ${d.mean():+7.2f} ({100*b.pn.sum()/b['take'].sum():+4.0f}%), t {d.mean()/max(d.std(),1e-9)*n**.5:+.1f}, up {(d>0).sum()} down {(d<0).sum()}"
if True: F={60:get("all.pkl"),300:get("all300.pkl"),900:get("all900.pkl")}; E=.04
for g in ("rain","gas","ships","shippeak","rotten","wetmonth"):
    ev=F[60][F[60].g==g].k.unique(); print("===",g)
    for D,A in F.items(): x=A[(A.g==g)&(A.e>=E)]; print(f"  Kalshi's price {D:3d} s old: {line(cap(x),ev)}")
    x=F[60][(F[60].g==g)&(F[60].e>=E)].sort_values("ts"); first=x.groupby(["slug","l","yes"]).ts.transform("first")
    for m in (0.33,2,10,60): print(f"  from {m} minutes after the first cheap trade: {line(cap(x[x.ts>=first+60*m]),ev)}")
