"""Are our chances right in the last 2-14 minutes of 15-minute windows? All windows since October, Binance seconds, no trades used.  cal15.py eth sol xrp btc"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist, warnings; warnings.filterwarnings("ignore")
from oos import CUT; from scipy.stats import t as TD; from scipy.optimize import minimize
for coin in sys.argv[1:]:
    G=hist.Fix(coin,CUT.get(coin)); X=G.X; st=np.arange((X.s0+90000)//900*900,X.end-1000,900); A=lambda t:np.mean([X(t-j) for j in range(1,61)],axis=0); lo=A(st); up=A(st+900)>=lo; print("==",coin,len(st),"windows; model's own scale/tails at 10 min:",round(G.a[0],2),round(G.nu[0],1)); O=[]
    for left in (1.5,2,3,4,6,8,10,12,14):
        t=st+900-int(left*60); h=(st+900-40-t)/60; i=np.minimum(G.F.idx(t),len(G.Q.L)-1); v=G.Q.var(i,np.maximum(h,1/6)); z=np.log(X(t-1)/lo)/np.sqrt(v); w=np.where(z>=0,up,~up); az=np.abs(z); f=lambda p:-np.mean(np.where(w,TD.logcdf(az*np.exp(p[0]),np.exp(p[1])),TD.logsf(az*np.exp(p[0]),np.exp(p[1])))); r=minimize(f,[0.,1.8],method="Nelder-Mead").x; old=TD.cdf(az*G.a[0],G.nu[0]); b=[]
        for a,c in ((0,.3),(.3,.6),(.6,1),(1,1.5),(1.5,2.2),(2.2,9)):
            k=(az>=a)&(az<c); b.append(f"{100*(w[k].mean()-old[k].mean()):+.1f}")
        O.append((left,round(np.exp(r[0]),2),round(min(np.exp(r[1]),99),1))); print(f"  {left:4.1f} min left: best scale {np.exp(r[0]):.2f} tails {min(np.exp(r[1]),99):.1f} | won minus our chance, c, by distance 0 .3 .6 1 1.5 2.2 sd:"," ".join(b),f"(se {100*.5/np.sqrt(len(st)/5):.1f})")
