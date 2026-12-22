"""B12h.pkl with the hedge booked at the coin's price at the end of the trade's own second instead of two seconds before it"""
import sys, io, contextlib; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import fix12, slowlib, slowall; from scipy.stats import t as TD
B=pd.read_pickle("B12h.pkl"); M=slowlib.markets(); o=[]
for coin in ("btc","eth"):
    Q,F,var,par=fix12.model(coin); X=slowall.Spot(coin); T=B[B.coin==coin].copy(); m=M.reindex(T.market); lo,hi=m.lo.values.astype(float),m.hi.values.astype(float); ii=np.minimum(F.idx(T.ts.values.astype(float)),len(Q.L)-1); h=np.maximum(T.left.values,1.); sd=np.sqrt(var(ii,h)); LS=fix12.LS; a=np.interp(np.log(h),np.log(LS),[p[0] for p in par]); nu=np.interp(np.log(h),np.log(LS),[p[1] for p in par])
    def p(S): up=lambda k:TD.sf(np.log(np.maximum(k,1e-9)/S)/sd*a,nu); return np.where(lo>0,up(lo),1.)-np.where(np.isfinite(hi),up(np.where(np.isfinite(hi),hi,1.)),0.)
    j=(p(X(T.ts.values))-p(T.S.values))*np.where(T.yes,1,-1); T["j"]=j; T["hret"]=T.hret+j; o.append(T)
B=pd.concat(o); B.to_pickle("B12j.pkl"); print("rows",len(B),"mean jump for the taker",round(100*B.j.mean(),3),"c")
