"""Is the edge ours or the takers'? The rule's result when a taker bought the side we find cheap (as in all tests so far), and when the last taker did the opposite:
sold into it, so that nobody clever had just picked it. We then pay the taker's price plus the spread.  opp.py [EDGE]"""
import sys, os, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from vsize import buys
rd=pd.read_pickle; m=float(sys.argv[1]) if len(sys.argv)>1 else .04
def flip(A,sp):
    B=A.copy(); h=A.ret-A.hret; q=1-A.q+sp; f=1-A.f; w=1-A.won; fee=.01*q*(1-q); B["q"]=q; B["f"]=f; B["won"]=w; B["yes"]=~A.yes.astype(bool); B["edge"]=f-q-fee; B["ret"]=w-q-fee; B["hret"]=B.ret+h; return B
def out(P,b=.9):
    y=P.ret-b*(P.ret-P.hret); w=y.groupby(P["T"]).agg(["sum","size"]); k=y.mean(); return f"{len(P):5d} buys {100*k:+5.1f}c ({k/(np.sqrt(((w['sum']-w['size']*k)**2).sum())/len(y)):+4.1f}) held; price {P.q.mean():.2f} gap {100*P.edge.mean():.0f}c"
hc=pickle.load(open("hc.pkl","rb")); g=lambda f,i:rd(f)[i]
S={"BTC hourly windows, old":(lambda i:g("oos-h-btc.pkl",i),4,50),"BTC hourly windows, new":(lambda i:hc[i],4,50),"ETH hourly windows, old":(lambda i:g("oos-h-eth.pkl",i),4,50),"BTC noon":(lambda i:g("oos-n-btc.pkl",i),15,175),"ETH noon":(lambda i:g("oos-n-eth.pkl",i),15,175),"BTC hourly strikes":(lambda i:g("hs-btc.pkl",i),4,110),"ETH hourly strikes":(lambda i:g("hs-eth.pkl",i),4,110)}
for nm,(L,l0,l1) in S.items():
    for i in (1,3):
        try: A=L(i)
        except Exception as e: print(nm,i,repr(e)[:80]); continue
        k=dict(gap=300,nmax=5,l0=l0,l1=l1,q0=.2,q1=.9,m=m); print(f"{nm:24s} price {i} s old | with the taker {out(buys(A,**k))}",flush=True)
        for sp in (.01,.02,.03): print(f"{'':37s} | against, spread {100*sp:.0f}c {out(buys(flip(A,sp),**k))}",flush=True)
