"""opp.py for 15-minute windows: Bitcoin (fee 0.05) and the other coins"""
import sys,glob; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, hist, fix15, w15, warnings; warnings.filterwarnings("ignore")
from vsize import buys
def flip(A,sp,fr):
    B=A.copy(); h=A.ret-A.hret; q=1-A.q+sp; f=1-A.f; w=1-A.won; fee=fr*q*(1-q); B["q"]=q; B["f"]=f; B["won"]=w; B["yes"]=~A.yes.astype(bool); B["edge"]=f-q-fee; B["ret"]=w-q-fee; B["hret"]=B.ret+h; return B
def out(P,b=.9):
    if len(P)<20: return "few"
    y=P.ret-b*(P.ret-P.hret); w=y.groupby(P["T"]).agg(["sum","size"]); k=y.mean(); t=lambda z,zz:""; r=f"{len(P):5d} buys {100*k:+5.1f}c ({k/(np.sqrt(((w['sum']-w['size']*k)**2).sum())/len(y)):+4.1f})"
    for nm,j in (("fav",P.q>=.5),("dog",P.q<.5)): r+=f" {nm} {100*y[j].mean():+.1f}c ({y[j].mean()/(y[j].std()/np.sqrt(j.sum())):+.1f}, {j.sum()})"
    return r
c=sys.argv[1]
if c=="btc":
    F=[f for f in sorted(glob.glob("/home/user/audit/d/takers/out/takers-15m-*.csv.zst")) if sys.argv[2]<=f[-16:-8]<=sys.argv[3]]; G=fix15.Fix15("btc",cut="2026-11-25"); w15.hist.Fix=lambda *x,**k:G; A5=w15.load("btc",files=F,lags=(1,3)); fr=.05
    for A in A5:
        x=.04*A.q*(1-A.q); A["edge"]-=x; A["ret"]-=x; A["hret"]-=x
else: A5=pd.read_pickle(f"w15b-{c}.pkl")[:2]; fr=.01; print("==",c)
for ag,A in zip((1,3),A5):
    k=dict(gap=60,nmax=5,l0=1.5,l1=14.5,q0=.2,q1=.9,m=.04); print(f"price {ag} s old | with the taker {out(buys(A,**k))}")
    for sp in (.01,.02): print(f"               | against, spread {100*sp:.0f}c {out(buys(flip(A,sp,fr),**k))}",flush=True)
