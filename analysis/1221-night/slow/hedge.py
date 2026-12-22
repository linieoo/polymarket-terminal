"""Removes the luck of Bitcoin's direction: result of each trade minus the gain of a (paper) Bitcoin hedge rebalanced every minute with the model's own delta."""
import sys; sys.path.insert(0,"/home/user/audit/slow")
import numpy as np, pandas as pd
def path(F,t0,T,lo,hi,kind="above",up=1.,step=1):
    """minute times t, fair p(t), hedge gain from t to the end for 1 share of Yes"""
    n0=int((t0-F.t0)//60); n1=int((T-F.t0)//60); i=np.arange(n0,n1,step)      # price known at the start of minute i: lp[i]
    t=F.t0+i*60.; S=np.exp(F.lp[i]); S1=np.exp(F.lp[np.minimum(i+step,n1)]); e=2e-4
    def P(S):
        if kind=="hit": return F.touch(t,np.full(len(t),T),lo,bool(up),S)
        a=F.above(t,np.full(len(t),T),max(lo,1.),S) if lo>0 else np.ones(len(t)); b=F.above(t,np.full(len(t),T),hi,S) if np.isfinite(hi) else 0.
        return a-b
    p=P(S); d=(P(S*(1+e))-P(S*(1-e)))/(2*e*S); g=d*(S1-S)
    return t,p,np.cumsum(g[::-1])[::-1]
def tab(g,X,w="sz",by="event",r="hret"):
    def f(v):
        d=(v[r]*v[w]).groupby(v[by]).sum(); return pd.Series({"trades":len(v),"$k":(v.q*v[w]).sum()/1e3,"q":np.average(v.q,weights=v[w]),"fair":np.average(v.f,weights=v[w]),"won":np.average(v.won,weights=v[w]),"raw c":100*(v.ret*v[w]).sum()/v[w].sum(),"hedged c":100*(v[r]*v[w]).sum()/v[w].sum(),"hedged %":100*(v[r]*v[w]).sum()/(v.q*v[w]).sum(),"n":len(d),"t":d.mean()/d.std()*len(d)**.5 if len(d)>2 else 0})
    return X.groupby(g,observed=True).apply(f,include_groups=False).round(3).to_string()
