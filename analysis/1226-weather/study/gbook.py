"""our chances of every range by Google's newest run, every quarter of an hour, next to the market's.  build(name, mode) -> D (rows), PM and Q (n x 11); cached"""
import sys; ARG=sys.argv; sys.argv=["x"]
from dayeval import *
import os
def build(name,mode):
    fn=f"gb_{name}_{mode}.pkl"; src=[f"dayg_{name}_{mode}_{q}.pkl" for q in (0,15,30,45)]
    if os.path.exists(fn) and os.path.getmtime(fn)>max(os.path.getmtime(f) for f in src): return pd.read_pickle(fn)
    L=[]
    for q,f in zip((0,15,30,45),src): x=load(f); x["q"]=x.h*4+q//15; L.append(x)
    D=pd.concat(L).sort_values(["ev","q"]).reset_index(drop=True); PM=chances(D); q=mids(D.ev.values,D.tau.values.astype("int64")); D["qs"]=q.sum(1); Q=q/np.maximum(D.qs.values,1e-9)[:,None]; out=(D,PM.astype("float32"),Q.astype("float32"),q.astype("float32")); pd.to_pickle(out,fn); return out
HC=[-36,-24,-12,-6,0,4,7,9,11,13,15,23]
def pooled(D,PM,Q,step=7,first=10,hc=HC):
    """chances mixed with the market's own, weights by kind and hour class from earlier days only (first: days to learn before the first bet)"""
    P=np.full(PM.shape,np.nan); W={}; di=D.di.values; c=np.digitize(D.h.values,hc[1:-1]); good=np.isfinite(Q).all(1)&(D.qs.values<np.where(D.kind=="high",1.3,1.8))&(D.qs.values>.8); full=(D.q.values%4==0)
    for kind in ("high","lowe"):
        K=(D.kind==kind).values&good
        for s in range(di.min()+first,di.max()+1,step):
            te=K&(di>=s)&(di<s+step); tr=K&(di<s-1)&full
            for k in np.unique(c[te]):
                a=tr&(c==k); b=te&(c==k)
                if a.sum()<300: continue
                x=fit(np.maximum(PM[a],1e-5),np.clip(Q[a],1e-4,1),D.w.values[a]); x=np.clip(x,0,2); W[kind,k,s]=x; P[b]=pool(np.maximum(PM[b],1e-5),np.clip(Q[b],1e-4,1),x)
    return P,W
def score(D,PM,Q,P):
    r=np.arange(len(D)); w=D.w.values; ok=np.isfinite(P).all(1); L=lambda x:-np.log(np.maximum(x[r,w],1e-4)); T=pd.DataFrame(dict(kind=D.kind,h=pd.cut(D.h,HC,right=False),d=D.d,ours=L(PM),market=L(np.nan_to_num(Q)),both=L(np.nan_to_num(P))))[ok]; T["gain"]=1000*(T.market-T.both); g=T.groupby(["kind","h"],observed=True); a=g[["ours","market","both","gain"]].mean(); d=T.groupby(["kind","h","d"],observed=True).gain.mean().groupby(["kind","h"],observed=True); a["t"]=d.mean()/d.std()*d.size()**.5; a["days"]=d.size(); return a.round(3)
