"""The last minutes of the strikes: does the rule also pay in the last 4 minutes, and is there a safe rule?"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from vsize import buys
def tst(y,k):
    if len(y)<9: return f"few {len(y)}"
    w=y.groupby(k).agg(["sum","size"]); m=y.mean(); return f"{100*m:+.1f}c (t {m/(np.sqrt(((w['sum']-w['size']*m)**2).sum())/len(y)):+.1f}, {len(y)})"
for nm,f in (("hourly strikes BTC","hs-btc.pkl"),("hourly strikes ETH","hs-eth.pkl"),("noon BTC","oos-n-btc.pkl"),("noon ETH","oos-n-eth.pkl"),("noon B3","B3h.pkl")):
    L=pd.read_pickle(f); L=L if isinstance(L,(list,tuple)) else [L]
    for i in ((1,3) if len(L)>3 else (0,)):
        A=L[i]; print(f"{nm} price {i} s old: trades with less than 4 min left {(A.left<4).sum()}, min left {A.left.min():.2f}, $ a day there {(A[A.left<4]['size']*A[A.left<4].q).sum()/((A['T'].max()-A['T'].min())/86400):.0f}")
        A=A.assign(y=A.ret-.9*(A.ret-A.hret))
        for l0,l1 in ((0,1),(1,2),(2,4),(4,8)):
            o=[]
            for q0,q1,m in ((.1,.5,.04),(.5,.9,.03),(.9,.985,.01),(.9,.985,.02)):
                P=buys(A,gap=30,nmax=3,l0=l0,l1=l1,q0=q0,q1=q1,m=m); o.append(f"{q0}-{q1} {100*m:.0f}c: {tst(P.y,P['T'])}, won {P.won.mean():.2f} at {P.q.mean():.2f}, ${(P['size']*P.q).median():.0f}" if len(P) else "-")
            print(f"   {l0}-{l1} min left: "+" | ".join(o))
