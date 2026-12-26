"""station-corrected mix of the models, learned only from earlier days"""
from base import *
from runs import SHORT
D=pd.read_pickle(sys.argv[1] if len(sys.argv)>1 and sys.argv[1].endswith("pkl") else "daymix.pkl"); GLOB=[m for m in SHORT if m!="nbm"]
def corrected(D,k,half=20.,n0=3.):
    """every model's extreme plus its running mean error at the station for the same hour (errors known by then: days before the day before)"""
    out=D.sort_values(["st","h","d"]).copy()
    for m in SHORT:
        e=out[k]-out[f"{k}_{m}"]; lagged=2     # at -24 h yesterday is not over yet
        def f(x):
            v=x.shift(lagged).values; b=np.zeros(len(v)); s=w=0.; q=.5**(1/half)
            for i in range(len(v)):
                s*=q; w*=q
                if np.isfinite(v[i]): s+=v[i]; w+=1
                b[i]=s/(w+n0)
            return pd.Series(b,index=x.index)
        out[f"c_{m}"]=out[f"{k}_{m}"]+e.groupby([out.st,out.h]).transform(lambda x:f(x)); 
    return out
def mix(C,k,first=dt.date(2026,10,25),ridge=3.,mods=GLOB,step=7):
    """weights by hour, refitted every week on everything before; weights >= 0 that add up to 1 are approached with a ridge towards equal ones"""
    from scipy.optimize import nnls
    C=C.copy(); C["mu"]=np.nan; C["sg"]=np.nan; W={}
    for h,g in C.groupby("h"):
        X=g[[f"c_{m}" for m in mods]].values; X=np.where(np.isfinite(X),X,np.nanmean(X,1,keepdims=True)); y=g[k].values; d=g.d.values; ok=np.isfinite(X).all(1)&np.isfinite(y); us=g.unit.values=="F"; nb=g.c_nbm.values
        for s in pd.date_range(first,C.d.max()+dt.timedelta(days=1),freq=f"{step}D").date:
            tr=ok&(d<s-dt.timedelta(days=1)); te=ok&(d>=s)&(d<s+dt.timedelta(days=step))
            if tr.sum()<200 or not te.any(): continue
            c=X.mean(1); Z=X-c[:,None]; r=np.sqrt(ridge*len(mods)); B=np.vstack([Z[tr],r*np.eye(len(mods)),1e3*np.ones(len(mods))]); t=np.concatenate([y[tr]-c[tr],np.full(len(mods),r/len(mods)),[1e3]]); w,_=nnls(B,t); mu=c+Z@w
            # United States: the National Blend on top
            hasn=us&np.isfinite(nb); q=tr&hasn; v=0.
            if q.sum()>100: a=nb[q]-mu[q]; v=float(np.clip((a*(y[q]-mu[q])).sum()/((a*a).sum()+20*.5),0,1))
            mu=np.where(hasn,mu+v*(np.nan_to_num(nb)-mu),mu); e=y-mu; G=float(np.sqrt(np.mean(e[tr]**2))); S=pd.Series(e[tr]**2).groupby(g.st.values[tr]).agg(["sum","size"]); sd=np.sqrt((S["sum"]+15*G*G)/(S["size"]+15)); W[h,s]=(w,v,G)
            C.loc[g.index[te],"mu"]=mu[te]; C.loc[g.index[te],"sg"]=np.array([sd.get(q,G) for q in g.st.values[te]])
    return C,W
if __name__=="__main__":
    un={CITY[c]:u for c,u in zip(*[pd.read_pickle("meta.pkl")[x] for x in ("city","unit")]) if c in CITY}; D["unit"]=D.st.map(un).fillna("C"); out={}
    for k in ("mx","mn"):
        C=corrected(D,k); print("\n",k,"mean abs error by hour: every model after the station's correction, then the mix"); C,W=mix(C,k); g=C[C.mu.notna()]
        T=g.groupby("h").apply(lambda x:pd.Series({**{m:(x[k]-x[f"c_{m}"]).abs().mean() for m in SHORT},"plain mean":(x[k]-x[[f"c_{m}" for m in GLOB]].mean(axis=1)).abs().mean(),"MIX":(x[k]-x.mu).abs().mean(),"n":len(x)}),include_groups=False); print(T.round(3).to_string()); s=max(q for _,q in W); print("weights, last fit:",{h:(dict(zip(GLOB,W[h,s][0].round(2))),"nbm %.2f sd %.2f"%W[h,s][1:]) for h in sorted({a for a,_ in W})}); out[k]=C
    pd.to_pickle(out,"emos2.pkl")
