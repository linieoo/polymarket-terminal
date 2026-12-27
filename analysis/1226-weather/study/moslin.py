"""how much of the learned gain does a plain linear correction get?  walk-forward as in mosfit.py"""
import warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, datetime as dt
R=pd.read_pickle("mosfeat.pkl"); P=pd.read_pickle("mospred.pkl"); first=(dt.date(2026,10,1)-dt.date(2025,10,1)).days
base=["e12","e40","e4"]; more=base+["rng","cc_x","cc_b","ws_x","ws_b","dep","eve","trend","second","dp","m0","m1","m2","o0","o1","o2","s1","c1","u_x","v_x","td_x","fx"]
def ridge(X,y,w,l): 
    A=X.T@(X*w[:,None])+l*np.eye(X.shape[1]); return np.linalg.solve(A,X.T@(y*w))
def run(low,feats,lam,inter=False):
    g=R[R.low==low].copy(); g=g[g.di>=20]; feats=[f for f in feats if f in g and g[f].notna().any()]; Z=g[feats].astype(float); med=Z.median(); Z=Z.fillna(med); mu,sd=Z.mean(),Z.std()+1e-9; Z=((Z-mu)/sd).clip(-4,4).values; S=np.zeros((len(g),51)); S[np.arange(len(g)),g.si.values]=1; cols=[np.ones((len(g),1)),Z,S*.7]
    if inter:
        for f in ("rng","cc_x","ws_x","dep"): 
            if f in feats: cols.append(S*Z[:,[feats.index(f)]]*.5)
    X=np.concatenate(cols,1); y=np.clip(g.e.values,-6,6); di=g.di.values; out=np.full(len(g),np.nan)
    for b in range(first,int(di.max())+1,10):
        tr=di<b-1; te=(di>=b)&(di<b+10); w=.5**((b-di[tr])/60.); 
        if te.any(): out[te]=X[te]@ridge(X[tr],y[tr],w,lam)
    g["p"]=out; return g[g.p.notna()]
for low in (0,1):
    q=P[P.low==low].set_index(["si","di"]); 
    for nm,f,l,i in (("own errors only",base,30,False),("linear",more,30,False),("linear, strong ridge",more,120,False),("+ airport slopes",more,60,True),("+ airport slopes, strong",more,200,True)):
        g=run(low,f,l,i).set_index(["si","di"]); k=g.index.intersection(q.index); g,z=g.loc[k],q.loc[k]; late=g.d>=dt.date(2026,11,23); e=lambda p,m:np.abs(g.fx+p-g.y)[m].mean(); al=pd.Series(True,index=g.index); print("low " if low else "high",f"{nm:26s} all since 1 Oct: plain {e(0,al):.3f}, e12 {e(z.e12,al):.3f}, this {e(g.p,al):.3f}, trees {e(z.fix,al):.3f}, half and half {e((g.p+z.fix)/2,al):.3f} | since 23 Nov: {e(z.e12,late):.3f} {e(g.p,late):.3f} {e(z.fix,late):.3f} {e((g.p+z.fix)/2,late):.3f}")
