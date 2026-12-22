"""Bitcoin's 15-minute (or 5-minute) windows, fee 0.05, the either-side rule at prices real takers paid.  b15.py FROM TO [lag]"""
import sys,glob; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, hist, fix15, w15, warnings; warnings.filterwarnings("ignore")
from w15b import res,tst
a,b=sys.argv[1:3]; lags=[int(x) for x in sys.argv[3].split(",")]; F=[f for f in sorted(glob.glob("/home/user/audit/d/takers/out/takers-15m-*.csv.zst")) if a<=f[-16:-8]<=b]; G15=fix15.Fix15("btc",cut="2026-11-25"); print("scales",G15.sc.round(2),len(F),"days"); w15.hist.Fix=lambda *x,**k:G15; A5=w15.load("btc",files=F,lags=lags)
for ag,A in zip(lags,A5):
    x=.04*A.q*(1-A.q); A["edge"]-=x; A["ret"]-=x; A["hret"]-=x
    for m in (.02,.04,.06):
        r=res(A,m); h=res(A,m,sell=False)
        if r is None: print(ag,m,"few"); continue
        lf=(r["T"]+40-r.ts)/60; g=A[(A.edge>=m)&(A.q>=.2)&(A.q<=.9)&(A.left>=1.5)]; print(f"price {ag} s old, {100*m:.0f}c: sold at fair {tst(r.f,r['T'])} raw {100*r.y.mean():+.1f}% | held {tst(h.f,h['T'])} | fav {tst(r.f[r.q>=.5],r['T'][r.q>=.5])} dog {tst(r.f[r.q<.5],r['T'][r.q<.5])} | left<4 {tst(r.f[lf<4],r['T'][lf<4])} 8+ {tst(r.f[lf>=8],r['T'][lf>=8])} | takers there ${(g.q*g['size']).sum()/len(F):.0f} a day",flush=True)
