"""Does the option market's volatility (Binance BVOL) make our volatility forecast better, 1 hour to 7 days ahead? Folds in time; log-likelihood of the return per 1,000 forecasts"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, mid4, warnings; warnings.filterwarnings("ignore")
from scipy.stats import t as TD; from scipy.optimize import minimize
def fit_t(y):
    r=minimize(lambda p:-np.mean(TD.logpdf(y*np.exp(p[0]),np.exp(p[1]))+p[0]),[.1,1.8],method="Nelder-Mead"); return r.x
for coin,C in (("btc","BTC"),("eth","ETH")):
    Q=mid4.lead(coin); F=Q.F; V=np.load(f"/home/user/audit/bvol/{C}.npy"); V=V[V[:,1]>5]; ts=F.ts if hasattr(F,"ts") else None
    n=len(F.lp); T=int(F.ts[0])+60*np.arange(n); k=np.searchsorted(V[:,0],T,side="right")-1; iv=np.where(k>=0,V[np.maximum(k,0),1],np.nan); age=np.where(k>=0,T-V[np.maximum(k,0),0],1e9); iv[age>86400]=np.nan; liv=2*np.log(iv/100); r2=np.r_[0,np.cumsum(np.diff(F.lp)**2)]
    print(coin,"minutes",n,"with index",np.isfinite(liv).mean().round(3),"cut at",F.cut)
    for h in (60,180,400,720,1440,2880,4320,10080):
        i=np.arange(43300,min(n,len(Q.L))-h-1,13); i=i[np.isfinite(liv[i])]; sv=F.cse[i+h]-F.cse[i]; rv=np.log((r2[i+h]-r2[i])/sv+Q.eps); y=F.lp[i+h]-F.lp[i]; A=np.c_[np.ones(len(i)),Q.L[i]]; B=np.c_[A,liv[i]]; I=np.c_[np.ones(len(i)),liv[i]]
        K=np.minimum((np.arange(len(i))*6)//len(i),5); g={}; ll={}
        for nm,X in (("own",A),("own+index",B),("index",I)):
            tot=np.zeros(len(i))
            for f in range(6):
                te=K==f; tr=(~te)&((i<i[te][0]-h-1440)|(i>i[te][-1]+h+1440)); b=np.linalg.lstsq(X[tr],rv[tr],rcond=None)[0]; m=X@b; b0=np.log(np.mean(y[tr]**2/sv[tr]/np.exp(m[tr]))); z=y/np.sqrt(sv*np.exp(m+b0)); p=fit_t(z[tr]); tot[te]=TD.logpdf(z[te]*np.exp(p[0]),np.exp(p[1]))+p[0]-.5*np.log(sv[te]*np.exp(m[te]+b0))
            ll[nm]=tot
        d=ll["own+index"]-ll["own"]; blk=(i//max(1440,h)); bm=np.array([d[blk==u].mean() for u in np.unique(blk)]); late=i>=F.cut; b=np.linalg.lstsq(B,rv,rcond=None)[0]
        print(f"  {h/60:5.1f} h: own+index minus own {1000*d.mean():+6.1f} (t {bm.mean()/bm.std()*len(bm)**.5:+.1f}), since 1 Nov {1000*d[late].mean() if late.any() else np.nan:+6.1f} | index alone minus own {1000*(ll['index']-ll['own']).mean():+7.1f} | weights own {b[1:-1].sum():.2f} index {b[-1]:.2f} | by fold "+" ".join(f"{1000*d[K==f].mean():+.0f}" for f in range(6)),flush=True)
