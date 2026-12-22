"""Last three hours of above/between markets with the sharper volatility (5 and 15 minutes in it): better picks?"""
import sys; sys.path[:0]=["/home/user/audit/hr"]; import numpy as np, pandas as pd, mid4, slowall, vsim, slowlib; from scipy.stats import t as TD; from scipy.optimize import minimize; from vsim import run, show
A=vsim.A; out=[]; M=slowlib.markets(); LS=(10,20,30,45,60,90,120,180)
for coin in ("btc","eth"):
    Q=mid4.lead(coin); F=Q.F; par=[]
    for l in LS:
        i=np.arange(43300,F.cut-l,7); y=(F.lp[i+l]-F.lp[i])/np.sqrt(Q.var(i,np.full(len(i),float(l)))); f=lambda p:-np.mean(TD.logpdf(y*np.exp(p[0]),np.exp(p[1]))+p[0]); r=minimize(f,[.2,1.6],method="Nelder-Mead"); par.append((np.exp(r.x[0]),np.exp(r.x[1])))
    print(coin,"scale/df by minutes left",[(l,round(a,2),round(b,1)) for l,(a,b) in zip(LS,par)])
    T=A[(A.coin==coin)&(A.left<=180)&(A.left>=2)].copy(); m=M.reindex(T.market); lo,hi=m.lo.values.astype(float),m.hi.values.astype(float); t=T.ts.values.astype(float); ii=np.minimum(F.idx(t),len(Q.L)-1); h=np.maximum(T.left.values,1.); sd=np.sqrt(Q.var(ii,h)); a=np.interp(np.log(h),np.log(LS),[p[0] for p in par]); nu=np.interp(np.log(h),np.log(LS),[p[1] for p in par]); up=lambda k:TD.sf(np.log(np.maximum(k,1e-9)/T.S.values)/sd*a,nu); p=np.where(lo>0,up(lo),1.)-np.where(np.isfinite(hi),up(np.where(np.isfinite(hi),hi,1.)),0.); T["f0"]=T.f; T["f"]=np.where(T.yes,p,1-p); T["edge"]=T.f-T.q-T.feec; out.append(T)
B=pd.concat(out); lg=lambda p,w:-np.mean(np.where(w>0,np.log(np.clip(p,1e-3,1)),np.log(np.clip(1-p,1e-3,1)))); g=B.assign(b=B.left//10).sample(frac=1,random_state=2).drop_duplicates(["market","b"]); print("log loss old fair",lg(g.f0,g.won).round(4),"new fair",lg(g.f,g.won).round(4),"price",lg(g.q,g.won).round(4),"n",len(g))
rest=A[~((A.left<=180)&(A.left>=2))]; vsim.A=pd.concat([rest,B]).sort_index()
for nm,a in {"new fair 0.25-2h e1 cap10":(.01,.5,.98,.25,2,10.),"new fair 0.25-2h e2 .6-.98 cap10":(.02,.6,.98,.25,2,10.),"new fair 0.25-2h e2 .5-.98 cap25":(.02,.5,.98,.25,2,25.),"new fair 0.25-2h e3 .5-.98 cap25":(.03,.5,.98,.25,2,25.),"new fair 1-3h e2 cap25":(.02,.5,.98,1,3,25.)}.items(): show(nm,*run(*a))
B.to_pickle("B3h.pkl")
