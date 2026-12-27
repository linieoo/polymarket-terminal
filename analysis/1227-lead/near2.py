import pandas as pd,numpy as np
A=pd.read_pickle("near.pkl"); A=A[A.g.isin(["gas","ships","shippeak","rotten"])&A.won.notna()&(A.ts<A.close)&(A.high-A.low<=.1)&(A.c>.02)&(A.c<.98)&(A.e>=.04)&(A.k!="KXRT-BYA")].copy()
def cap(y,usd=20.):
    y=y.sort_values("ts"); y=y.assign(u=y["size"]*y.c); cum=y.groupby(["slug","l","yes"]).u.cumsum(); y["take"]=np.clip(usd-(cum-y.u),0,y.u); y=y[y["take"]>0].copy(); y["pn"]=y["take"]/y.c*y.pnl; return y
for g in ("gas","ships","shippeak","rotten"):
    x=A[A.g==g]
    for name,z in (("exact",x[x.near<.1]),("one step off",x[(x.near>=.1)&(x.near<1.5)]),("2-3 steps",x[(x.near>=1.5)&(x.near<3.5)]),("more",x[x.near>=3.5])):
        if not len(z): continue
        z=cap(z); s=z.groupby("slug").pn.sum(); r=z.groupby(["slug","l","yes"]).agg(u=("take","sum"),p=("pn","sum")); print(f"{g:9s} {name:12s} {len(r):4d} sides ${z['take'].sum():6.0f} {z.pn.sum():+7.0f} ({100*z.pn.sum()/z['take'].sum():+4.0f}%) questions {len(s)} t {s.mean()/s.std()*len(s)**.5 if len(s)>2 else 0:+.1f} won {100*(r.p>0).mean():.0f}%")
