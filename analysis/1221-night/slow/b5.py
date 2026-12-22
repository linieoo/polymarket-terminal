"""The same rule in Bitcoin's 5-minute windows (fee 0.05).  b5.py FROM TO"""
import sys,glob; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, hist, fix15, w15, warnings; warnings.filterwarnings("ignore")
from w15b import res,tst
a,b=sys.argv[1:3]; F=[f for f in sorted(glob.glob("/home/user/audit/d/takers/out/takers-5m-*.csv.zst")) if a<=f[-16:-8]<=b]; G=fix15.Fix15("btc",cut="2026-11-25",step=300,lefts=(.75,1,1.5,2,2.5,3,3.5,4,4.5)); w15.hist.Fix=lambda *x,**k:G; lags=(1,2,3); A5=w15.load("btc",tag="5m",step=300,files=F,lags=lags); print("scales",G.sc.round(2),len(A5[0]),"trades")
for ag,A in zip(lags,A5):
    x=.04*A.q*(1-A.q); A["edge"]-=x; A["ret"]-=x; A["hret"]-=x
    for (q0,q1,nm) in ((.5,.95,"favourites"),(.2,.5,"underdogs")):
        r=res(A,.04,q0=q0,q1=q1,gap=30,nmax=5,l0=.75,l1=4.8)
        if r is None: print(nm,"few"); continue
        g=A[(A.edge>=.04)&(A.q>=q0)&(A.q<=q1)&(A.left>=.75)]; print(f"{nm} 4c+, price {ag} s old: {tst(r.f,r['T'])}, raw {100*r.y.mean():+.1f}% | ${(g.q*g['size']).sum()/len(F):.0f} a day",flush=True)
