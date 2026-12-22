"""Chance model for 15-minute windows: LeadFair's volatility, scale by minutes left fitted to all windows before `cut` (Binance seconds, no trades), normal tails."""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist
from oos import CUT; from scipy.stats import norm; from scipy.optimize import minimize_scalar
LEFT=np.array([1.5,2,3,4,6,8,10,12,14])
class Fix15(hist.Fix):
    def __init__(s,coin,cut="2026-12-01",step=900,lefts=LEFT,volcut=None):
        super().__init__(coin,volcut if volcut is not None else CUT.get(coin)); X=s.X; c=pd.Timestamp(cut).timestamp(); st=np.arange((X.s0+90000)//step*step,min(X.end,c)-step-100,step); A=lambda t:np.mean([X(t-j) for j in range(1,61)],axis=0); lo=A(st); up=A(st+step)>=lo; s.lefts=np.asarray(lefts,float); s.sc=[]
        for left in s.lefts:
            t=st+step-int(left*60); h=(st+step-40-t)/60; i=np.minimum(s.F.idx(t),len(s.Q.L)-1); z=np.log(X(t-1)/lo)/np.sqrt(s.Q.var(i,np.maximum(h,1/6))); w=np.where(z>=0,up,~up); az=np.abs(z); s.sc.append(np.exp(minimize_scalar(lambda p:-np.mean(np.where(w,norm.logcdf(az*np.exp(p)),norm.logsf(az*np.exp(p)))),bounds=(-.7,.9),method="bounded").x))
        s.sc=np.array(s.sc)
    def up(s,t,T,K,S):
        i=np.minimum(s.F.idx(t),len(s.Q.L)-1); h=np.maximum((T-t)/60,1/6); return norm.sf(np.log(np.maximum(K,1e-9)/S)/np.sqrt(s.Q.var(i,h))*np.interp(h+2/3,s.lefts,s.sc))
if __name__=="__main__":
    for c in sys.argv[1:]: g=Fix15(c); print(c,dict(zip(g.lefts,g.sc.round(2))))
