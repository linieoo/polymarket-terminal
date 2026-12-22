"""opp.py (we do the opposite of the last taker and pay his price + 1c) with the hedge booked at the coin's price right after the trade"""
import sys, os, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import rest3; from vsize import buys
m=.04
def flip(A,sp):
    B=A.copy(); h=A.ret-A.hret; q=1-A.q+sp; f=1-A.f; w=1-A.won; fee=.01*q*(1-q); B["q"]=q; B["f"]=f; B["won"]=w; B["yes"]=~A.yes.astype(bool); B["edge"]=f-q-fee; B["ret"]=w-q-fee; B["hret"]=B.ret+h; return B
def out(P,b=.9):
    y=P.ret-b*(P.ret-P.hret); w=y.groupby(P["T"]).agg(["sum","size"]); k=y.mean(); t=lambda s:s; g=lambda x:f"{100*(P.ret-b*(P.ret-P.hret))[x].mean():+.1f}" if x.sum()>20 else "few"; return f"{len(P):5d} buys {100*k:+5.1f}c (t {k/(np.sqrt(((w['sum']-w['size']*k)**2).sum())/len(y)):+4.1f}) raw {100*P.ret.mean():+.1f}c, favourites {g(P.q>=.5)}, underdogs {g(P.q<.5)}"
L={"BTC strikes":(4,110),"ETH strikes":(4,110),"noon BTC Sep-Oct":(15,175),"noon ETH Sep-Oct":(15,175),"noon new (2 s)":(15,175),"noon SOL":(15,175),"BTC hourly new":(4,50),"BTC hourly old":(4,50),"ETH hourly old":(4,50),"SOL hourly new":(4,50),"BTC 4h old":(4,175),"ETH daily":(15,175)}
for i in (1,3):
    D=rest3.data(i)
    for nm,(l0,l1) in L.items():
        if i==1 and nm in ("noon new (2 s)",): continue
        A=D[nm](); k=dict(gap=300,nmax=5,l0=l0,l1=l1,q0=.2,q1=.9,m=m); print(f"{nm:17s} price {i} s old | with {out(buys(A,**k))} | against {out(buys(flip(A,.01),**k))}",flush=True)
