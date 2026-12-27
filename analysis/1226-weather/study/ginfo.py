"""how much do our forecasts add to the prices of the recorded books (17-26 December)? weights fitted leaving out the day itself.  ginfo.py gv_X.pkl..."""
from gbook import *
import sim2
def logloo(D,PM,Q,hc=HC):
    w=D.w.values; r=np.arange(len(D)); P=np.full(PM.shape,np.nan); c=np.digitize(D.h.values,hc[1:-1]); out=[]
    for kind in ("high","lowe"):
        for k in range(len(hc)-1):
            g=(D.kind.values==kind)&(c==k)&np.isfinite(PM).all(1)&np.isfinite(Q).all(1)
            if g.sum()<200: continue
            ds=D.d.values[g]; pm,q,ww=np.maximum(PM[g],1e-5).astype(float),np.clip(Q[g],1e-4,1).astype(float),w[g]; X=[]; p=np.zeros(pm.shape)
            for d in np.unique(ds): a=ds!=d; x=np.clip(fit(pm[a],q[a],ww[a]),-.5,2); X.append(x); p[~a]=pool(pm[~a],q[~a],x)
            P[np.where(g)[0]]=p; L=lambda x:-np.log(np.maximum(x[np.arange(len(ww)),ww],1e-4)); gain=1000*(L(q)-L(p)); by=pd.Series(gain).groupby(ds).mean(); X=np.array(X); out.append((kind,f"{hc[k]}..{hc[k+1]}",len(np.unique(D.ev.values[g])),L(pm).mean(),L(q).mean(),L(p).mean(),gain.mean(),by.mean()/by.std()*len(by)**.5,(by>0).sum(),len(by),X[:,0].mean(),X[:,1].mean()))
    return P,pd.DataFrame(out,columns="kind hours events ours market both gain t up days w_ours w_market".split())
def recorded(src,every=30):
    """rows of the recorded days, prices from the books themselves (middle, a wide book counts less)"""
    D,PM,Q,q=build(src); step=D.attrs["step"]; i=np.where((D.d.values>=dt.date(2026,12,17))&(D.q.values%max(every//step,1)==0))[0]; X=D.iloc[i].reset_index(drop=True); b,a,has=sim2.quotes(X.ev.values,X.tau.values.astype("int64")); m=np.where(a-b>.3,b+(a-b)/4,(a+b)/2); s=m.sum(1); ok=has.all(1)&(s>.8)&(s<np.where(X.kind=="high",1.25,1.6)); return X[ok].reset_index(drop=True),PM[i][ok],(m/s[:,None])[ok],b[ok],a[ok]
if __name__=="__main__":
    for f in ARG[1:]: X,PM,Q,b,a=recorded(f); P,T=logloo(X,PM,Q); print(f); print(T.round(3).to_string())
