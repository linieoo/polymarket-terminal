"""is the profit in ranges whose ends are Kalshi's own thresholds, or in those we have to draw a curve between?"""
import json,gzip,pandas as pd,numpy as np
src=open("twinall.py").read(); import re; exec("def span"+src.split("def span")[1].split("def over")[0])
P=json.load(gzip.open("hist/pairs.json.gz","rt")); T=dict(gas=.0001,ships=1,shippeak=1,rotten=1); D={}
for x in P:
    if x["g"] not in T: continue
    t=T[x["g"]]; S=sorted(m[4] for m in x["m"] if m[3]=="greater" and m[4] is not None)
    for a in x["p"]:
        e=span(a["l"],t)
        if not e: continue
        gap=0.
        for v,add in ((e[0],-t),(e[1],0.)):
            if v is None: continue
            v=v+add; lo=[s for s in S if s<=v+t*.6]; hi=[s for s in S if s>=v-t*1.6]
            near=min((abs(s-v) for s in S),default=9e9)
            if near>t*1.1 and lo and hi: gap=max(gap,min(hi)-max(lo))
        D[x["slug"],a["l"]]=gap
A=pd.read_pickle("all.pkl"); A=A[A.g.isin(T)&A.won.notna()&(A.ts<A.close)&(A.high-A.low<=.1)&(A.c>.02)&(A.c<.98)&(A.e>=.04)&(A.k!="KXRT-BYA")].copy(); A["gap"]=[D.get(k,np.nan) for k in zip(A.slug,A.l)]
def cap(y,usd=20.):
    y=y.sort_values("ts"); y=y.assign(u=y["size"]*y.c); cum=y.groupby(["slug","l","yes"]).u.cumsum(); y["take"]=np.clip(usd-(cum-y.u),0,y.u); y=y[y["take"]>0].copy(); y["pn"]=y["take"]/y.c*y.pnl; return y
B=cap(A)
for g,y in B.groupby("g"):
    cuts=[-1,0,2,5,10,100] if g!="gas" else [-1,0,.002,.0051,.02]
    for c,z in y.groupby(pd.cut(y.gap,cuts),observed=True):
        s=z.groupby("slug").pn.sum(); r=z.groupby(["slug","l","yes"]).agg(u=("take","sum"),p=("pn","sum")); print(f"{g:9s} gap {str(c):12s} {len(r):4d} sides ${z['take'].sum():6.0f} {z.pn.sum():+7.0f} ({100*z.pn.sum()/z['take'].sum():+4.0f}%) questions {len(s)} t {s.mean()/s.std()*len(s)**.5 if len(s)>2 else 0:+.1f} won {100*(r.p>0).mean():.0f}%")
print(B.gap.isna().sum(),"without a gap known")
