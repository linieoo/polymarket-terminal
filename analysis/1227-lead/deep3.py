"""the kinds that hold up: size of the bets, time, price, side, concentration, lateness"""
import pandas as pd,numpy as np,sys,time
A=pd.read_pickle("all.pkl"); A=A[(A.c>.02)&(A.c<.98)&A.won.notna()&(A.ts<A.close)].copy(); A["wide"]=A.high-A.low; A=A[A.wide<=.1]; E=.04
def cap(y,usd=20.):
    y=y.sort_values("ts"); y=y.assign(u=y["size"]*y.c); cum=y.groupby(["slug","l","yes"]).u.cumsum(); y["take"]=np.clip(usd-(cum-y.u),0,y.u); y=y[y["take"]>0].copy(); y["pn"]=y["take"]/y.c*y.pnl; return y
def line(b,ev):
    if len(b)<3: return f"{len(b)} buys"
    d=b.groupby("k").pn.sum().reindex(ev).fillna(0); n=len(ev); return f"{len(b):5d} buys ${b['take'].sum()/n:6.1f} an event, ${d.mean():+7.2f} ({100*b.pn.sum()/b['take'].sum():+4.0f}%), t {d.mean()/max(d.std(),1e-9)*n**.5:+.1f}, up {(d>0).sum()} down {(d<0).sum()}"
for g in ("rain","gas","ships","shippeak","rotten","wetmonth"):
    x=A[A.g==g]; ev=x.k.unique(); G=x[x.e>=E]; print(f"\n=== {g}, from {100*E:.0f}c, {len(ev)} events")
    for u in (20,50,100,300): print(f"  at most ${u}: {line(cap(G,u),ev)}")
    B=cap(G); 
    for nm,m in (("yes",B.yes==1),("no",B.yes==0)): print(f"  {nm:12s} {line(B[m],ev)}")
    for a,b in ((0,.1),(.1,.25),(.25,.5),(.5,.75),(.75,.9),(.9,1)): print(f"  paid {a:.2f}-{b:.2f} {line(B[(B.c>=a)&(B.c<b)],ev)}")
    left=(B.close-B.ts)/3600
    for a,b in ((0,3),(3,8),(8,16),(16,30),(30,72),(72,168),(168,800)):
        m=(left>=a)&(left<b)
        if m.sum()>4: print(f"  {a}-{b} h before Kalshi closes {line(B[m],ev)}")
    d=B.groupby("k").pn.sum().sort_values(); print("  best",d.tail(3).round(0).to_dict(),"worst",d.head(3).round(0).to_dict(),"| without the best tenth:",round(d[:-max(1,len(ev)//10)].sum()/len(ev),1)); mid=np.median([B[B.k==k].end.iloc[0] for k in B.k.unique()]); h1=[k for k in ev if x[x.k==k].end.iloc[0]<=mid]; print("  first half",line(B[B.k.isin(h1)],np.array(h1)),"| second half",line(B[~B.k.isin(h1)],np.array([k for k in ev if k not in set(h1)])))
    w=G.assign(u=G["size"]*G.c).groupby("w").agg(u=("u","sum"),n=("u","size"),ev=("k","nunique")).sort_values("u",ascending=False); print("  who buys what is cheap:",len(w),"wallets, the first five have",f"{w.u.head(5).sum()/w.u.sum():.0%}",[(i,round(r.u),int(r.n),int(r.ev)) for i,r in w.head(5).iterrows()])
