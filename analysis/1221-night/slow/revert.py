"""Does the coin's price come back after our signals? The fair price of the side we would buy, L seconds after the trade, against the fair price right after the trade (0 on average if the coin's price is fair).  revert.py COIN [5|15]"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, hist, fix15, warnings; warnings.filterwarnings("ignore")
c=sys.argv[1]; STEP=int(sys.argv[2])*60 if len(sys.argv)>2 else 300; G=fix15.Fix15(c,cut="2026-11-27",step=STEP,lefts=[1.5,2,3,4,4.9]) if STEP==300 else fix15.Fix15(c); X=G.X
if STEP==300: L=pd.read_pickle(f"w5-{c}.pkl"); A=L[1]; A["f0"]=L[0].f.values; A["f3"]=L[2].f.values
else:
    L=pd.read_pickle(f"w15b-{c}.pkl"); A=L[0].copy(); J=pd.read_pickle(f"l01-15m-{c}.pkl").groupby(["market","ts","yes"]).f0.first(); A["f0"]=J.reindex(A.set_index(["market","ts","yes"]).index).values; A["f3"]=L[1].f.values
A=A[(A.edge>=.04)&(A.q>=.15)&(A.q<=.95)&(A.left>=1.2)]; A=A[~A.duplicated(["market","ts","yes"])].reset_index(drop=True); T1=pd.Timestamp("2026-12-14 15:00").timestamp(); Av=lambda t:np.mean([X(t-j) for j in range(1,61)],axis=0); mk=np.unique(A.market); lo=pd.Series(Av(mk),index=mk).reindex(A.market).values; t=A.ts.values.astype(float); T=A.market.values+STEP-40.; sg=A.yes.values.astype(bool)
def m_(x,g): w=pd.DataFrame({"x":x,"g":g}).dropna().groupby("g").x.agg(["sum","size"]); m=w["sum"].sum()/w["size"].sum(); return f"{100*m:+5.2f} (t {m/(np.sqrt(((w['sum']-w['size']*m)**2).sum())/w['size'].sum()):+.1f})"
def fair(l): p=G.up(np.minimum(t+l,T-10),T,lo,X(np.minimum(t+l,T-10).astype(int))); return np.where(sg,p,1-p)
f0=fair(0); o={l:fair(l)-f0 for l in (1,2,3,5,10,20,40,60)}
for nm,k in (("before",(t<T1)),("since",(t>=T1))):
    if k.sum()<50: continue
    for lab,kk in (("all",k),("cheap for the 3 s old price too",k&(A.f3-A.q>=.045).values),("only for the newest price",k&(A.f3-A.q<.045).values)):
        print(c,STEP//60,"min",nm,lab,int(kk.sum()),"signals | paid",round(A.q[kk].mean(),3),"fair 1 s before",round(A.f[kk].mean(),3),"right after",round(f0[kk].mean(),3),"| fair later minus right after, c:"," ".join(f"{l}s {m_(o[l][kk],A.market[kk].values)}" for l in o),"| won - fair right after",m_((A.won.values-f0)[kk],A.market[kk].values),flush=True)
