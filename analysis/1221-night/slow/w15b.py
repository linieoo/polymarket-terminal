"""XRP/ETH/SOL 15-minute windows with the chance model made for them.  w15b.py xrp"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, hist, vexit, fix15, w15, warnings; warnings.filterwarnings("ignore")
from vsize import buys
def tst(f,k): w=f.groupby(k).agg(["sum","size"]); m=f.mean(); return f"{100*m:+.1f}% (t {m/(np.sqrt(((w['sum']-w['size']*m)**2).sum())/len(f)):+.1f}, {len(f)})"
def res(A,m,q0=.2,q1=.9,l0=1.5,l1=14.5,gap=60,nmax=5,sell=True):
    P=buys(A,gap=gap,nmax=nmax,l0=l0,l1=l1,q0=q0,q1=q1,m=m)
    if len(P)<30: return None
    r=vexit.sell(A,P,0. if sell else 9,nxt=2 if sell else 0,minl=.5); y=(r.pnl/r.q).values.astype(float); x=(r.h/r.q).values.astype(float); b=np.linalg.lstsq(np.c_[np.ones(len(x)),x],y,rcond=None)[0][1]; r=r.reset_index(drop=True); r["f"]=y-b*x; r["y"]=y; return r
if __name__=="__main__":
    coin=sys.argv[1]; hist.Fix_old=hist.Fix; G15=fix15.Fix15(coin); print("scales",G15.sc.round(2)); w15.hist.Fix=lambda *a,**k:G15; A5=w15.load(coin); pd.to_pickle(A5,f"w15b-{coin}.pkl")
    for ag,A in zip((1,3,5),A5):
        for m in (.03,.04,.06):
            r=res(A,m); h=res(A,m,sell=False); lf=(r["T"]+40-r.ts)/60; d=r["T"]; print(f"price {ag} s old, {100*m:.0f}c: sold at fair {tst(r.f,r['T'])} raw {100*r.y.mean():+.1f}% | held {tst(h.f,h['T'])} | fav {tst(r.f[r.q>=.5],r['T'][r.q>=.5])} dog {tst(r.f[r.q<.5],r['T'][r.q<.5])} | left<4 {tst(r.f[lf<4],r['T'][lf<4])} 4-8 {tst(r.f[(lf>=4)&(lf<8)],r['T'][(lf>=4)&(lf<8)])} 8+ {tst(r.f[lf>=8],r['T'][lf>=8])}",flush=True)
