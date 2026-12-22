"""Is the forecast's level right lately? scale (1 = right, above 1 = moves were smaller than forecast) by week, for the tables the bots use.  v2.py btc"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/work","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist, warnings; warnings.filterwarnings("ignore")
from scipy.stats import t as TD; from scipy.optimize import minimize_scalar
coin=sys.argv[1]; G=hist.Fix(coin); F=G.F; Q=G.Q; n=len(F.lp)-1; a0=int((pd.Timestamp("2026-06-01").timestamp()-F.t0)//60)
O={}
for h in (8,18,38,80,120):
    i=np.arange(a0,n-h,3); i=i[i<len(Q.L)]; v=Q.var(i,np.full(len(i),float(h))); a=np.interp(np.log(h),hist.LL,G.a); nu=np.interp(np.log(h),hist.LL,G.nu); z=(F.lp[i+h]-F.lp[i])/np.sqrt(v)*a; w=pd.to_datetime(F.t0+60*i,unit="s"); d=pd.DataFrame(dict(z=z,k=w.strftime("%m-")+((w.day-1)//10).astype(str)))
    def sc(x): return minimize_scalar(lambda s:-np.mean(TD.logpdf(x*np.exp(s),nu)+s),bounds=(-1,1),method="bounded").x
    O[h]=d.groupby("k").z.apply(lambda x:np.exp(sc(x.values)))
print(pd.DataFrame(O).round(2).T.to_string())
