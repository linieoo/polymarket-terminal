"""dollars from the small twins: the first cheap buys of every side, at most $20 a side, never more than was really traded"""
import pandas as pd,numpy as np,sys,time
T=pd.read_pickle("all.pkl"); T=T[(T.c>.02)&(T.c<.98)&T.won.notna()&(T.ts<T.close)].copy(); T["wide"]=T.high-T.low; WIDE=float(sys.argv[1]) if len(sys.argv)>1 else .1
T["day"]=T.end//86400
def cap(y,usd=20):
    y=y.sort_values("ts"); y=y.assign(u=y["size"]*y.c); cum=y.groupby(["slug","l","yes"]).u.cumsum(); y["take"]=np.clip(usd-(cum-y.u),0,y.u); y=y[y["take"]>0].copy(); y["pn"]=y["take"]/y.c*y.pnl; return y
def show(nm,b,ev):
    if len(b)<5: print(f"{nm:26s} {len(b)} buys"); return
    d=b.groupby("k").pn.sum().reindex(ev).fillna(0); n=len(ev); print(f"{nm:26s} {len(b):5d} buys, ${b['take'].sum()/n:6.1f} an event, profit ${d.mean():+6.2f} an event ({100*b.pn.sum()/b['take'].sum():+4.0f}%), t {d.mean()/max(d.std(),1e-9)*n**.5:+.1f}, up {(d>0).sum()}, down {(d<0).sum()} of {n}, paid {np.average(b.c,weights=b['take']):.2f} won {np.average(b.won,weights=b['take']/b.c):.2f}")
ls=lambda p,w:float(-np.log(np.clip(np.where(w==1,p,1-p),.01,1)).mean())
for g,x in T.groupby("g",sort=False):
    G=x[x.wide<=WIDE]; ev=x.k.unique(); print(f"\n=== {g}: {len(ev)} events, {time.strftime('%d %b',time.gmtime(x.end.min()))} to {time.strftime('%d %b',time.gmtime(x.end.max()))}, {len(x)} trades (${(x.c*x['size']).sum()/len(ev):.0f} an event), Kalshi within {100*WIDE:.0f}c in {len(G)/len(x):.0%}; log score: Kalshi {ls(G.f,G.won):.3f}, price paid {ls(G.c,G.won):.3f}")
    show("all, from -100c",cap(G),ev)
    for e in (.02,.04,.06,.1): show(f"from {100*e:.0f}c",cap(G[G.e>=e]),ev)
    show("Kalshi's own bid, 2c",cap(G[G.fs-G.c-G.fee>=.02]),ev)
