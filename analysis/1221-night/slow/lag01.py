"""Our fair price with the coin's price of the trade's own second (after the trade) and of the second before, for the files that lack it: hedges of resting orders must be booked after the fill.  lag01.py KIND COIN -> l01-KIND-COIN.pkl (market ts yes q size f0 f1)"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
kind,coin=sys.argv[1:3]; sys.argv=sys.argv[:1]
if kind in ("u","f","d","e","h"):
    import win; J=win.table(kind,coin,lags=(0,1))
elif kind=="15m":
    import hist,fix15,w15; G=fix15.Fix15(coin); w15.hist.Fix=lambda *a,**k:G; J=w15.load(coin,lags=(0,1))
elif kind=="noon":
    import mid4,slowall,slowlib; from scipy.stats import t as TD; from scipy.optimize import minimize
    B=pd.read_pickle("B3h.pkl"); M=slowlib.markets(); LS=(10,20,30,45,60,90,120,180); J=[]
    T=B[B.coin==coin].copy(); Q=mid4.lead(coin); F=Q.F; par=[]; X=slowall.Spot(coin)
    for l in LS:
        i=np.arange(43300,F.cut-l,7); y=(F.lp[i+l]-F.lp[i])/np.sqrt(Q.var(i,np.full(len(i),float(l)))); r=minimize(lambda p:-np.mean(TD.logpdf(y*np.exp(p[0]),np.exp(p[1]))+p[0]),[.2,1.6],method="Nelder-Mead"); par.append((np.exp(r.x[0]),np.exp(r.x[1])))
    m=M.reindex(T.market); lo,hi=m.lo.values.astype(float),m.hi.values.astype(float); t=T.ts.values.astype(float); ii=np.minimum(F.idx(t),len(Q.L)-1); h=np.maximum(T.left.values,1.); sd=np.sqrt(Q.var(ii,h)); a=np.interp(np.log(h),np.log(LS),[p[0] for p in par]); nu=np.interp(np.log(h),np.log(LS),[p[1] for p in par])
    for lag in (0,1):
        S=X(T.ts.values-lag); up=lambda k:TD.sf(np.log(np.maximum(k,1e-9)/S)/sd*a,nu); p=np.where(lo>0,up(lo),1.)-np.where(np.isfinite(hi),up(np.where(np.isfinite(hi),hi,1.)),0.); Z=T.copy(); Z["f"]=np.where(T.yes,p,1-p); J.append(Z)
A=J[0][["market","ts","T","yes","q","size"]].copy(); A["f0"]=J[0].f.values; A["f1"]=J[1].f.values; A.to_pickle(f"l01-{kind}-{coin}.pkl"); print(kind,coin,len(A),"jump in the trade's second, for the taker:",round(100*(A.f0-A.f1).mean(),3),"c")
