"""our chances of every range by the newest forecasts, every few minutes, next to the market's.  build("gv_x.pkl") -> D (rows), PM, Q (n x 11, adding up to one), q (raw middles); cached"""
import sys; ARG=sys.argv; sys.argv=["x"]
from dayeval import *
import os
def build(src):
    fn=src.replace("gv_","gb_")
    if os.path.exists(fn) and os.path.getmtime(fn)>os.path.getmtime(src): return pd.read_pickle(fn)
    D=pd.read_pickle(src); I=meta[meta.st.notna()&meta.w.notna()]; I=I[np.isfinite(LO[I.index.values]).all(1)]; key=pd.Series(I.index.values,index=pd.MultiIndex.from_arrays([I.kind.astype(str),I.st.astype(str),I.date])); u=D[["kind","st","d"]].drop_duplicates(); u["ev"]=key[~key.index.duplicated()].reindex(pd.MultiIndex.from_frame(u)).fillna(-1).values; D=D.merge(u,on=["kind","st","d"]); D=D[D.ev>=0].copy(); D["ev"]=D.ev.astype(int); D["w"]=meta.w.reindex(D.ev).values.astype(int); step=round(np.median(np.diff(np.sort(D.h[D.ev==D.ev.iloc[0]].unique())))*60); D["q"]=np.round((D.h+36)*60/step).astype(int); D=D.sort_values(["ev","q"]).reset_index(drop=True); D.attrs["step"]=step
    PM=np.concatenate([chances(D.iloc[i:i+200000]) for i in range(0,len(D),200000)]).astype("float32"); q=np.concatenate([mids(D.ev.values[i:i+200000],D.tau.values[i:i+200000].astype("int64")) for i in range(0,len(D),200000)]); D["qs"]=q.sum(1); Q=q/np.maximum(D.qs.values,1e-9)[:,None]; out=(D,PM,Q.astype("float32"),q.astype("float32")); pd.to_pickle(out,fn); return out
HC=[-36,-24,-12,-6,0,4,7,9,11,13,15,23]
def pooled(D,PM,Q,step=7,first=10,hc=HC,shrink=None):
    """chances mixed with the market's own, weights by kind and hour class from earlier days only (first: days to learn before the first bet)"""
    P=np.full(PM.shape,np.nan,"float32"); W={}; di=D.di.values; c=np.digitize(D.h.values,hc[1:-1]); good=np.isfinite(Q).all(1)&(D.qs.values<np.where(D.kind=="high",1.3,1.8))&(D.qs.values>.8); full=np.abs(D.h.values-np.round(D.h.values))<1e-3
    for kind in ("high","lowe"):
        K=(D.kind==kind).values&good
        for s in range(di.min()+first,di.max()+1,step):
            te=K&(di>=s)&(di<s+step); tr=K&(di<s-1)&full
            for k in np.unique(c[te]):
                a=tr&(c==k); b=te&(c==k)
                if a.sum()<300: continue
                x=fit(np.maximum(PM[a],1e-5).astype(float),np.clip(Q[a],1e-4,1).astype(float),D.w.values[a]); x=np.clip(x,0,2); W[kind,k,s]=x; P[b]=pool(np.maximum(PM[b],1e-5),np.clip(Q[b],1e-4,1),x)
    return P,W
PER=[("to 15 Nov",dt.date(2026,10,1),dt.date(2026,11,16)),("to 13 Dec",dt.date(2026,11,16),dt.date(2026,12,14)),("since 14 Dec",dt.date(2026,12,14),dt.date(2027,1,1))]
def score(D,PM,Q,P):
    full=np.abs(D.h.values-np.round(D.h.values))<1e-3; ok=np.isfinite(P).all(1)&full; r=np.where(ok)[0]; w=D.w.values[r]; L=lambda x:-np.log(np.maximum(x[r,w],1e-4)); X=D.iloc[r]; T=pd.DataFrame(dict(kind=X.kind.values,h=pd.cut(X.h.values,HC,right=False),d=X.d.values,ours=L(PM),market=L(Q),both=L(P))); T["gain"]=1000*(T.market-T.both); g=T.groupby(["kind","h"],observed=True); a=g[["ours","market","both","gain"]].mean(); d=T.groupby(["kind","h","d"],observed=True).gain.mean().groupby(["kind","h"],observed=True); a["t"]=d.mean()/d.std()*d.size()**.5; a["days"]=d.size()
    for n,x,y in PER: z=T[(T.d>=x)&(T.d<y)]; a["gain "+n]=z.groupby(["kind","h"],observed=True).gain.mean()
    return a.round(3)
