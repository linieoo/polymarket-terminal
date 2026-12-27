"""what counts: Kalshi's level or its moves?  chance of a range = softmax(w x logit(Polymarket's middle) + a x (gap now - usual gap) + c x usual gap), the gap = logit(Kalshi) - logit(Polymarket),
the usual gap = its running mean with a half-life.  Fitted on the results.  kalmove.py kind part(old|new|all) [stations out]"""
import sys; KIND,PART=sys.argv[1:3]; OUT=sys.argv[3].split(",") if len(sys.argv)>3 else []; sys.argv=["x"]
import numpy as np,pandas as pd
from scipy.optimize import minimize
X=pd.read_pickle(f"kalgridh_{KIND}.pkl"); Z=np.load(f"kalgridh_{KIND}.npz"); P,q=Z["P"].astype(float),Z["q"].astype(float)
k=np.isfinite(q).all(1)&~X.st.isin(OUT).values&(True if PART=="all" else X.rec.values==(PART=="new")); s=q.sum(1); k&=(s>.75)&(s<1.5); X,P,q=X[k].reset_index(drop=True),P[k],q[k]
lo=lambda p:np.log(np.clip(p,.004,.996)/(1-np.clip(p,.004,.996)))
def usual(X,g,half):
    """running mean of the gap up to five minutes ago; half in minutes"""
    out=np.full(g.shape,np.nan); t=X.t.values; ev=X.ev.values; st=np.flatnonzero(np.r_[True,ev[1:]!=ev[:-1]]); en=np.r_[st[1:],len(ev)]
    for a,b in zip(st,en):
        m=np.zeros(11); w=0.
        for i in range(a,b):
            if i>a: f=.5**((t[i]-t[i-1])/60/half); m,w=m*f+g[i-1]*(1-f),w*f+(1-f)
            if w>0 and t[i]-t[a]>=1800: out[i]=m/w
    return out
def fit(q,new,old,w,wt=None,n=3):
    F=[lo(q),new,old][:n]; live=(q>.004)
    def nll(b):
        u=sum(x*f for x,f in zip(b,F)); u=np.where(live,u,-30.); u-=u.max(1,keepdims=True); e=np.exp(u); p=e/e.sum(1,keepdims=True); return -np.log(np.maximum(p[np.arange(len(w)),w],1e-4)).mean()
    r=minimize(nll,[1.]+[.2]*(n-1),method="Nelder-Mead",options=dict(xatol=1e-3,fatol=1e-6,maxiter=600)); return r.x,r.fun,nll([1.]+[0.]*(n-1))
if __name__=="__main__":
    g=lo(P)-lo(q); print(KIND,PART,X.ev.nunique(),"markets",X.d.nunique(),"days"); half_hour=(X.t.values%1800==0)
    for half in (30,60,120,240,480):
        U=usual(X,g,half); new=g-U; line=f"half-life {half:3d} min: "
        for h0,h1 in ((-14,-6),(-6,0),(0,5),(5,9),(9,13),(-14,13)):
            r=np.isfinite(U).all(1)&half_hour&(X.h.values>=h0)&(X.h.values<h1); 
            if r.sum()<60: line+=f"| {h0}..{h1}: -"; continue
            x,f,f0=fit(q[r],new[r],U[r],X.w.values[r].astype(int)); line+=f"| {h0}..{h1}: w {x[0]:.2f} new {x[1]:+.2f} old {x[2]:+.2f} ({f0:.3f}->{f:.3f}) "
        print(line)
    r=half_hour&(X.h.values>=-14)&(X.h.values<13); x,f,f0=fit(q[r],g[r],g[r]*0,X.w.values[r].astype(int),n=2); print("gap as one:",x.round(2),round(f0,4),"->",round(f,4))
