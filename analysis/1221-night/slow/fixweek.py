"""The same volatility forecast for horizons of 12 hours to a week: better than SlowFair and than the market's price? Fitted before 1 November, tested on Nov-Dec trades"""
import sys, io, contextlib; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import fix12, slowlib; from scipy.stats import t as TD
fix12.HS=[120,180,270,400,600,760,1000,1440,2000,2880,4320,6500,10080]; fix12.LS=(180,400,720,1000,1440,2160,2880,4320,7000,10080)
with contextlib.redirect_stdout(io.StringIO()): import vsim
A=vsim.A; M=slowlib.markets(); o=[]
for coin in ("btc","eth"):
    Q,F,var,par=fix12.model(coin); print(coin,[(l,round(float(a),2),round(float(n),1)) for l,(a,n) in zip(fix12.LS,par)],flush=True); T=A[(A.coin==coin)&(A.left>=360)].copy(); m=M.reindex(T.market); lo,hi=m.lo.values.astype(float),m.hi.values.astype(float); ii=np.minimum(F.idx(T.ts.values.astype(float)),len(Q.L)-1); h=np.minimum(np.maximum(T.left.values,1.),10079); sd=np.sqrt(var(ii,h)); LS=fix12.LS; a=np.interp(np.log(h),np.log(LS),[p[0] for p in par]); nu=np.interp(np.log(h),np.log(LS),[p[1] for p in par])
    up=lambda k:TD.sf(np.log(np.maximum(k,1e-9)/T.S.values)/sd*a,nu); p=np.where(lo>0,up(lo),1.)-np.where(np.isfinite(hi),up(np.where(np.isfinite(hi),hi,1.)),0.); T["f0"]=T.f; T["f"]=np.where(T.yes,p,1-p); T["edge"]=T.f-T.q-T.feec; o.append(T)
B=pd.concat(o); B.to_pickle("Bweek.pkl"); lg=lambda p,w:-np.mean(np.where(w>0,np.log(np.clip(p,1e-3,1)),np.log(np.clip(1-p,1e-3,1))))
for a,b in ((360,720),(720,1440),(1440,2880),(2880,5760),(5760,10080)):
    g=B[(B.left>=a)&(B.left<b)]; g=g.assign(b=g.left//60).sample(frac=1,random_state=2).drop_duplicates(["market","b"]); print(f"{a//60}-{b//60} h: log loss old fair {lg(g.f0,g.won):.4f} new {lg(g.f,g.won):.4f} price {lg(g.q,g.won):.4f} half new half price {lg((g.f+g.q)/2,g.won):.4f} half old half price {lg((g.f0+g.q)/2,g.won):.4f} n {len(g)}",flush=True)
