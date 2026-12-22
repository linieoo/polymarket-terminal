"""Favourites and underdogs, by gap size, 'against the taker' (spread 1c) and 'with' him"""
import sys, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
sys.argv=["x"]; exec(open("opp.py").read().split("hc=pickle")[0]); rd=pd.read_pickle; hc=pickle.load(open("hc.pkl","rb"))
S={"strikes btc":(rd("hs-btc.pkl")[3],4,110,300),"strikes eth":(rd("hs-eth.pkl")[3],4,110,300),"noon btc":(rd("oos-n-btc.pkl")[3],15,175,600),"noon eth":(rd("oos-n-eth.pkl")[3],15,175,600),"noon B3 (Nov-Dec)":(rd("B3h.pkl"),15,175,600),"noon sol":(rd("oos-n-sol.pkl")[3],15,175,600),"4h btc":(rd("win-f-btc.pkl")[1],8,200,600),"4h new btc":(rd("w4-4h-btc.pkl"),8,200,600),"hourly btc old":(rd("oos-h-btc.pkl")[3],4,50,300),"hourly btc new 1s":(hc[1],4,50,300),"hourly btc new 3s":(hc[3],4,50,300)}
def cell(P,b=.9):
    if len(P)<15: return f"{'few':>18s}"
    y=P.ret-b*(P.ret-P.hret); w=y.groupby(P["T"]).agg(["sum","size"]); k=y.mean(); return f"{100*k:+5.1f}c ({k/(np.sqrt(((w['sum']-w['size']*k)**2).sum())/len(y)):+4.1f},{len(P):5d})"
for nm,(A,l0,l1,g) in S.items():
    for t,X in (("with",A),("against",flip(A,.01))):
        for s,(q0,q1) in (("dog .1-.5",(.1,.5)),("fav .5-.95",(.5,.95))):
            print(f"{nm:18s} {t:8s} {s:10s} "+" | ".join(f"{100*a:.0f}-{100*b:.0f}c {cell(buys(X,gap=g,nmax=5,l0=l0,l1=l1,q0=q0,q1=q1,m=a,mx=b))}" for a,b in ((.02,.03),(.03,.04),(.04,.06),(.06,.10),(.10,.5))),flush=True)
