"""resting orders after Kalshi: what would the other side of takers' trades have earned that paid at least X more than Kalshi's price says?  (maker pays no fee; at most $20 of our money on one side of one range)"""
import pandas as pd,numpy as np
A=pd.read_pickle("near.pkl"); A=A[(A.near<1.5)&A.won.notna()&(A.ts<A.close)&(A.high-A.low<=.1)&(A.k!="KXRT-BYA")&A.g.isin(["rain","gas","ships","shippeak","rotten"])].copy()
A["mc"]=1-A.c; A["mf"]=1-A.f; A["me"]=A.mf-A.mc; A["mp"]=(1-A.won)-A.mc            # what the maker paid, what it was worth by Kalshi, his edge, his result a share
A=A[(A.mc>.02)&(A.mc<.98)]
def cap(y,usd=20.):
    y=y.sort_values("ts"); y=y.assign(u=y["size"]*y.mc); cum=y.groupby(["slug","l","yes"]).u.cumsum(); y["take"]=np.clip(usd-(cum-y.u),0,y.u); y=y[y["take"]>0].copy(); y["pn"]=y["take"]/y.mc*y.mp; return y
half=A.groupby("g").close.median()
for g in ("rain","gas","rotten","ships","shippeak"):
    x=A[A.g==g]; n=x.slug.nunique()
    for lo,hi in ((.01,.02),(.02,.04),(.04,.07),(.07,.12),(.12,1)):
        z=x[(x.me>=lo)&(x.me<hi)]
        if len(z)<20: continue
        v=cap(z); s=v.groupby("slug").pn.sum(); a=v[v.close<=half[g]].groupby("slug").pn.sum(); b=v[v.close>half[g]].groupby("slug").pn.sum()
        print(f"{g:9s} {100*lo:3.0f}-{100*hi:3.0f}c over: {len(v):5d} trades ${v['take'].sum():6.0f} {v.pn.sum():+6.0f} ({100*v.pn.sum()/v['take'].sum():+4.0f}%) = ${v.pn.sum()/n:+6.2f} a question, t {s.mean()/s.std()*len(s)**.5:+.1f} | halves {a.sum():+.0f} {b.sum():+.0f}")
    v=cap(x[(x.me>=.03)]); s=v.groupby("slug").pn.sum(); print(f"{g:9s} all from 3c: ${v['take'].sum():.0f} {v.pn.sum():+.0f} ({100*v.pn.sum()/v['take'].sum():+.0f}%) = ${v.pn.sum()/n:+.2f} a question, t {s.mean()/s.std()*len(s)**.5:+.1f} of {len(s)}")
