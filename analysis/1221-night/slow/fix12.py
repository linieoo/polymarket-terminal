"""Fair price with 5- and 15-minute volatility in it for horizons up to 12 hours (LeadFair stops at 3), fitted before 1 November; then the rule 3-12 hours before noon"""
import sys, io, contextlib; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import lead1, mid4, slowlib; from scipy.stats import t as TD; from scipy.optimize import minimize
HS=[3,5,8,12,18,26,38,55,80,120,180,270,400,600,760]; LS=(10,20,30,45,60,90,120,180,270,400,560,720)
def model(coin):
    Q=mid4.lead(coin); F=Q.F; c=F.cut; r2=np.r_[0,np.cumsum(np.diff(F.lp)**2)]; B=[]
    for h in HS:
        i=np.arange(43300,c-h,7); sv=F.cse[i+h]-F.cse[i]; rv=np.log((r2[i+h]-r2[i])/sv+Q.eps); A=np.c_[np.ones(len(i)),Q.L[i]]; b=np.linalg.lstsq(A,rv,rcond=None)[0]; b[0]+=np.log(np.mean((F.lp[i+h]-F.lp[i])**2/sv/np.exp(A@b))); B.append(b)
    Q.b=np.array(B)
    def var(i,h):
        i=np.asarray(i); h=np.maximum(np.asarray(h,float),1.); L=Q.L[i]; q=np.interp(np.log(h),np.log(HS),np.arange(len(HS))); a=np.floor(q).astype(int); w=q-a; b=np.minimum(a+1,len(HS)-1); lv=lambda k:Q.b[k,0]+np.einsum("ij,ij->i",L,Q.b[k,1:]); e=np.minimum(i+np.ceil(h).astype(int),len(F.cse)-1); return np.exp(lv(a)*(1-w)+lv(b)*w)*(F.cse[e]-F.cse[i])*h/np.ceil(h)
    par=[]
    for l in LS:
        i=np.arange(43300,c-l,7); y=(F.lp[i+l]-F.lp[i])/np.sqrt(var(i,np.full(len(i),float(l)))); r=minimize(lambda p:-np.mean(TD.logpdf(y*np.exp(p[0]),np.exp(p[1]))+p[0]),[.1,1.8],method="Nelder-Mead"); par.append((np.exp(r.x[0]),np.exp(r.x[1])))
    return Q,F,var,par
if __name__=="__main__":
    with contextlib.redirect_stdout(io.StringIO()): import vsim
    A=vsim.A; M=slowlib.markets(); o=[]
    for coin in ("btc","eth"):
        Q,F,var,par=model(coin); print(coin,[(l,round(a,2),round(n,1)) for l,(a,n) in zip(LS,par)],flush=True); T=A[(A.coin==coin)&(A.left<=720)&(A.left>=10)].copy(); m=M.reindex(T.market); lo,hi=m.lo.values.astype(float),m.hi.values.astype(float); ii=np.minimum(F.idx(T.ts.values.astype(float)),len(Q.L)-1); h=np.maximum(T.left.values,1.); sd=np.sqrt(var(ii,h)); a=np.interp(np.log(h),np.log(LS),[p[0] for p in par]); nu=np.interp(np.log(h),np.log(LS),[p[1] for p in par])
        up=lambda k:TD.sf(np.log(np.maximum(k,1e-9)/T.S.values)/sd*a,nu); p=np.where(lo>0,up(lo),1.)-np.where(np.isfinite(hi),up(np.where(np.isfinite(hi),hi,1.)),0.); T["f0"]=T.f; T["f"]=np.where(T.yes,p,1-p); T["edge"]=T.f-T.q-T.feec; o.append(T)
    B=pd.concat(o); B.to_pickle("B12h.pkl"); lg=lambda p,w:-np.mean(np.where(w>0,np.log(np.clip(p,1e-3,1)),np.log(np.clip(1-p,1e-3,1))))
    for a,b in ((10,60),(60,180),(180,360),(360,720)):
        g=B[(B.left>=a)&(B.left<b)]; g=g.assign(b=g.left//15).sample(frac=1,random_state=2).drop_duplicates(["market","b"]); print(f"{a}-{b} min: log loss old fair {lg(g.f0,g.won):.4f} new {lg(g.f,g.won):.4f} price {lg(g.q,g.won):.4f} half new half price {lg((g.f+g.q)/2,g.won):.4f} n {len(g)}")
