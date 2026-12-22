"""15-minute windows on the newest days only, by price age.  w15n.py xrp 2026-12-18"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, hist, fix15, w15, w15b, warnings; warnings.filterwarnings("ignore")
if __name__=="__main__":
    coin,frm=sys.argv[1:3]; t0=pd.Timestamp(frm,tz="UTC").timestamp(); G=fix15.Fix15(coin); w15.hist.Fix=lambda *a,**k:G; A5=w15.load(coin); pd.to_pickle(A5,f"w15b-{coin}.pkl"); out=[]
    for ag,A in zip((1,3,5),A5):
        A=A[A["T"]>=t0]; print(ag,"windows",A["T"].nunique())
        for m in (.03,.04,.06):
            r=w15b.res(A,m)
            if r is None: continue
            lf=(r["T"]+40-r.ts)/60; print(f"  {100*m:.0f}c {w15b.tst(r.f,r['T'])} raw {100*r.y.mean():+.1f}% | fav {w15b.tst(r.f[r.q>=.5],r['T'][r.q>=.5])} dog {w15b.tst(r.f[r.q<.5],r['T'][r.q<.5])}")
