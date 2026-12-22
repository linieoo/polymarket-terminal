"""Who trades well days ahead (noon strikes 3-72 h, "hit" markets)? Markout of a wallet's buys: what the market's price does in the next hour, less what our price says the coin did, less the fee.
farwal.py -> persistence between two halves, and what copying the good ones a cent dearer would have earned"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, slowlib as s, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
def load(a):
    kind,c=a; A=pd.read_pickle(f"far/{kind}-{c}-d.pkl"); A["yes"]=A.yes.astype(bool); T=s.trades(kind,c); T["yes"]=(T.outcome=="Yes")==(T.side=="BUY"); T["q"]=np.where(T.side=="BUY",T.price,1-T.price)
    k=["market","ts","yes","q","size"]; T=T.drop_duplicates(k)[k+["wallet","side"]]; A=A.merge(T,on=k,how="left"); A=A[A.wallet.notna()]; H=A.left/60; A=A[(H>=3)&(H<72)] if kind!="hit" else A
    A=A.sort_values(["market","ts"],kind="stable").reset_index(drop=True); y=A.yes.values; qy=np.where(y,A.q,1-A.q); fy=np.where(y,A.f,1-A.f); m,_=pd.factorize(A.market); key=m*1e7+(A.ts.values-A.ts.min()); 
    for h in (600,3600,14400):  # mean price of the trades around h seconds later
        lo=np.searchsorted(key,key+h*.7); hi=np.searchsorted(key,key+h*1.3); g=np.r_[0,np.cumsum(qy-fy)]; n=hi-lo; same=(np.searchsorted(m,m,side="right")>=hi); d=np.where((n>0)&same,(g[hi]-g[lo])/np.maximum(n,1),np.nan)-(qy-fy); A[f"m{h}"]=np.where(y,d,-d)-.01*A.q*(1-A.q)
    return A.assign(kind=kind,c=c)
if __name__=="__main__":
    with ProcessPoolExecutor(4) as ex: A=pd.concat(ex.map(load,[(k,c) for k in ("above","between","hit") for c in ("btc","eth")]))
    A=A[(A.q>=.05)&(A.q<=.95)]; A["usd"]=A.q*A["size"]; A.to_pickle("far/wallets.pkl"); cut=pd.Timestamp("2026-11-25",tz="UTC").timestamp(); print(len(A),"trades",A.wallet.nunique(),"wallets; mean markout 10 min / 1 h / 4 h in cents:",[round(100*A[f"m{h}"].mean(),2) for h in (600,3600,14400)])
    for h in (600,3600,14400):
        X=A[A[f"m{h}"].notna()].assign(x=lambda d:d[f"m{h}"].clip(-.15,.15)); G=X.groupby([X.wallet,X.ts>=cut]).x.agg(["mean","size","std"]).unstack(); ok=(G["size"][False]>=40)&(G["size"][True]>=40); g=G[ok]; a,b=g["mean"][False],g["mean"][True]; t=a/(g["std"][False]/np.sqrt(g["size"][False])); top=t>2.5
        print(f"{h/60:.0f} min: {ok.sum()} wallets with 40+ trades in both halves, rank correlation {a.corr(b,method='spearman'):+.2f} | good in the first half (t>2.5): {top.sum()}, {100*a[top].mean():+.2f}c then, {100*b[top].mean():+.2f}c in the second half, {100*(b[top]>0).mean():.0f}% still positive")
