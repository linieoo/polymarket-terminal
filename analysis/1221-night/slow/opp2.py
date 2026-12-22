"""opp.py for every other market type"""
import sys, os, glob; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
sys.argv=["x"]; src=open("opp.py").read(); exec(src.split("hc=pickle")[0])
def fd(P,b=.9):
    y=P.ret-b*(P.ret-P.hret); return " fav {:+.1f}c ({}) dog {:+.1f}c ({})".format(100*y[P.q>=.5].mean(),(P.q>=.5).sum(),100*y[P.q<.5].mean(),(P.q<.5).sum())
NM={"h":("hourly windows, old",4,50),"u":("hourly windows, new",4,50),"f":("4-hour windows, old",8,200),"F":("4-hour windows, new",8,200),"d":("daily windows",15,175),"n":("noon",15,175)}
fs=sys.stdin.read().split()
for f in fs:
    A5=pd.read_pickle(f); A5=A5 if isinstance(A5,(list,tuple,dict)) else [A5]; key=f.split("-")[1]; coin=f.split("-")[2][:-4]
    nm,l0,l1=NM.get(key,NM["n"] if key.startswith("n") else NM["u"]); m=.04; k=dict(gap=300 if key in "hu" else 600,nmax=5,l0=l0,l1=l1,q0=.2,q1=.9,m=m)
    for i in ((0,1) if len(A5)==3 else (1,3) if len(A5)>3 else (0,)):
        A=A5[i]; P=buys(A,**k); Q=buys(flip(A,.01),**k); Q2=buys(flip(A,.02),**k)
        if len(P)<25: print(coin,nm,"few",len(P)); break
        print(f"{coin} {nm:20s} {'1 s' if i in (0,) and len(A5)>1 or (len(A5)>3 and i==1) else '3 s'} | with {out(P)[:33]} | against 1c {out(Q)[:33] if len(Q)>9 else 'few'}{fd(Q) if len(Q)>9 else ''} | 2c {out(Q2)[:33] if len(Q2)>9 else 'few'}",flush=True)
