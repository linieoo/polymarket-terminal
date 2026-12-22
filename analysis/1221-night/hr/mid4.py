"""Hourly/4h windows before the end: takers' prices against the measured leader's chance (lead1.py). Same trades as mid1.py, better fair price."""
import sys; sys.path[:0]=["/home/user/audit/hr","/home/user/audit/slow","/home/user/audit/scripts"]; import numpy as np, pandas as pd, pickle, lead1, slowall, warnings; warnings.filterwarnings("ignore")
from mid2 import pk, ln; from mid3 import late
def lead(coin):
    Q=lead1.Lead.__new__(lead1.Lead); import fair; Q.F=fair.Fair(slowall.SY[coin]); d=pickle.load(open(f"/home/user/audit/slow/lead-{slowall.SY[coin]}.pkl","rb")); Q.b,Q.eps,Q.par=d["b"],d["eps"],d["par"]; Q.L=np.log(lead1.feats(Q.F)+Q.eps); return Q
def redo(k,Q):
    T=pd.read_pickle(f"M-{k}.pkl"); W=60 if k[:2]=="1h" else 240; h=np.maximum((T.end.values-40.-T.ts.values)/60,1/3); sd0=None
    # the old z carries log(S/K); recover it from the old variance
    F=Q.F; ii=F.idx(T.ts.values.astype(float)); x=T.z.values*np.sqrt(F.var(ii,h)); v=Q.var(np.minimum(ii,len(Q.L)-1),h); z=x/np.sqrt(v); p=Q.chance(np.abs(z),W,T.left.values/60); T["pc0"]=T.pc; T["pc"]=np.where(z>=0,p,1-p); T["z"]=z; T["edge"]=T.pc-T.q-.01*T.q*(1-T.q); T["wid"]=T.kind+T.coin+T.start.astype(str); return T[(T.left>=240)]
def row(v):
    s=v["size"]; b=v.groupby("wid").apply(lambda g:pd.Series({"r":(g.ret*g["size"]).sum()}),include_groups=False); return pd.Series({"trades":len(v),"win":len(b),"usd":round(v.usd.sum()),"price":np.average(v.q,weights=s),"fair":np.average(v.pc,weights=s),"won":np.average(v.won,weights=s),"edge c":100*np.average(v.edge,weights=s),"ret %":100*(v.ret*s).sum()/v.usd.sum(),"t":b.r.mean()/b.r.std()*len(b)**.5 if len(b)>2 else np.nan})
if __name__=="__main__":
    out=[]
    for coin in ("btc","eth"):
        Q=lead(coin)
        for kind in ("1h","4h"): out.append(redo(f"{kind}-{coin}",Q))
    A=pd.concat(out); A.to_pickle("M4.pkl"); pd.set_option("display.width",220); L=A[(A.left>=600)&(A.left<=np.where(A.kind=="1h",3000,12600))]
    B=[-1,-.1,-.05,-.03,-.02,-.01,0,.01,.02,.03,.05,.1,1]
    print("all takers, 10+ min left, by edge to the new fair price"); print(L.groupby(pd.cut(L.edge,B),observed=True).apply(row,include_groups=False).round(3).to_string())
    f=L[L.q>=.5]; print("favourites only (price 50c+)"); print(f.groupby(pd.cut(f.edge,B),observed=True).apply(row,include_groups=False).round(3).to_string())
    w=L[L.wallet.str.startswith("0x20f35464cb")]; print("the calm trader"); print(w.groupby(pd.cut(w.edge,B),observed=True).apply(row,include_groups=False).round(3).to_string())
    print("old fair vs new fair vs price: log loss per trade (one random trade per window and 10 minutes)"); g=L.sample(frac=1,random_state=1).groupby(["wid",(L.left//600)]).head(1); ll=lambda p:-np.mean(np.where(g.won>0,np.log(np.clip(p,1e-3,1)),np.log(np.clip(1-p,1e-3,1)))); print({"old":ll(g.pc0).round(4),"new":ll(g.pc).round(4),"price":ll(g.q).round(4),"half new half price":ll((g.pc+g.q)/2).round(4),"n":len(g)})
