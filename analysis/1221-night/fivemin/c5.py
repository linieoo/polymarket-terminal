"""Fair price of 5-minute windows of any coin from Binance seconds alone; Chainlink's offset from the official price to beat. Fitted on October."""
import sys; sys.path[:0]=["/home/user/audit/work"]; import numpy as np, pandas as pd, glob, os, datetime as dt, pickle, altz
from scipy.stats import t as TD; from scipy.optimize import minimize
D="/home/user/audit/d/"
class Sec:
    def __init__(s,coin,a="2026-09-30",b="2026-12-21"):
        d=D+("bin1s" if coin=="btc" else "bin1s_"+coin); P=[p for p in sorted(glob.glob(d+"/2026-*.npy")) if a<=os.path.basename(p)[:10]<=b]; s.t0=int(dt.datetime.fromisoformat(os.path.basename(P[0])[:10]+"T00:00:00+00:00").timestamp()); x=np.concatenate([np.load(p) for p in P]).astype(float); i=np.maximum.accumulate(np.where(np.isnan(x),0,np.arange(len(x)))); s.x=x[i]; s.n=len(x); s.lx=np.log(s.x); s.cs=np.r_[0,np.cumsum(s.x)]; L=[]
        for k,w in ((5,60),(10,300),(10,3600),(30,86400)):
            r=np.zeros(s.n); r[k:]=(s.lx[k:]-s.lx[:-k])**2/k; c=np.r_[0,np.cumsum(r)]; j=np.maximum(np.arange(s.n)+1-w,0); L.append(np.log((c[np.arange(s.n)+1]-c[j])/w+1e-11))
        s.L=np.stack(L,1)
    def tw(s,e): return (s.cs[e]-s.cs[e-60])/60      # mean of the 60 seconds before e (index)
def w_(r): return np.where(r>60,r-40.,np.maximum(r,1)**3/10800.)
def fit(S,a,b,n=150000,seed=1):
    g=np.random.default_rng(seed); i=np.sort(g.integers(a-S.t0+90000,b-S.t0-400,n)); r=g.integers(15,290,n); e=i+1+r; done=np.clip(60-r,0,60); A=np.where(done>0,(S.cs[i+1]-S.cs[np.maximum(e-60,0)])/np.maximum(done,1),0); m=(done*A+(60-done)*S.x[i])/60; y=np.log(S.tw(e)/m); X=np.c_[np.ones(n),S.L[i]]; w=w_(r.astype(float)); f=lambda p:-np.mean(TD.logpdf(y/np.sqrt(np.exp(X@p[:5])*w+np.exp(p[6])),np.exp(p[5]))-.5*np.log(np.exp(X@p[:5])*w+np.exp(p[6])))
    q=minimize(f,[-3.,.1,.25,.25,.15,1.6,-21.],method="Nelder-Mead",options=dict(maxiter=4000,maxfev=4000,xatol=1e-3,fatol=1e-6)); return q.x,q.fun
def fair(S,p,start,step,K,ts,age,ebp=1.0):
    """P(up) at whole seconds ts-age for windows (start, step) with official K; arrays"""
    e=start+step-S.t0; i=ts-age-S.t0-1; base=K/S.tw(start-S.t0); r=e-1-i; done=np.clip(60-r,0,60); A=np.where(done>0,(S.cs[i+1]-S.cs[e-60])/np.maximum(done,1),0); m=(done*A+(60-done)*S.x[i])/60*base; v=np.exp(np.c_[np.ones(len(i)),S.L[i]]@p[:5])*w_(r.astype(float))+np.exp(p[6])+(ebp*1e-4)**2; z=np.log(m/K)/np.sqrt(v); return TD.cdf(z,np.exp(p[5])),z,r
if __name__=="__main__":
    u=lambda s:int(dt.datetime.fromisoformat(s+"T00:00:00+00:00").timestamp())
    for coin in sys.argv[1:]:
        S=Sec(coin); p,f=fit(S,u("2026-10-01"),u("2026-11-01")); pickle.dump(p,open(f"/home/user/audit/work/c5-{coin}.pkl","wb")); print(coin,"weights",np.round(p,3),"nll",round(f,4))
        if os.path.exists(D+f"alts/bi-{coin}.csv.zst"):
            spot,tw,bi,T=altz.load_alt(coin); s=np.array([t for t in tw.index if t%300==0 and t+300 in tw.index and S.t0+90000<t and t+300<S.t0+S.n]); b=tw[s].values/S.tw(s-S.t0); b2=tw[s+300].values/S.tw(s+300-S.t0); print("basis bp mean",round(1e4*(b.mean()-1),2),"sd of its change over 5 min bp",round(1e4*np.std(np.log(b2/b)),2),"windows",len(s))
            K=tw[s].values; fin=tw[s+300].values
            for left in (240,120,60,30):
                P,z,r=fair(S,p,s,300,K,s+300-left,0); up=fin>=K; q=np.maximum(P,1-P); ok=(P>=.5)==up; print(f"  left {left}: "+" ".join(f"{a:.2f}-{c:.2f}: said {q[(q>=a)&(q<c)].mean():.3f} was {ok[(q>=a)&(q<c)].mean():.3f} ({((q>=a)&(q<c)).sum()})" for a,c in ((.5,.65),(.65,.8),(.8,.92),(.92,1.01))))
