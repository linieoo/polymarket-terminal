"""newest run, older runs and the market's price together: does only the news count?  g3.py gv_new.pkl gv_old.pkl"""
from gbook import *
A=build(ARG[1]); B=build(ARG[2]); D,PM,Q,q=A; D2,PO,_,_=B; key=lambda d:d.ev.values.astype("int64")*10000+d.q.values; k2=pd.Series(np.arange(len(D2)),index=key(D2)).reindex(key(D)).values; ok=np.isfinite(k2); po=np.full(PM.shape,np.nan,"float32"); po[ok]=PO[k2[ok].astype(int)]
L=lambda x:np.log(np.maximum(x,1e-4)); r_=np.arange
def fit3(X,w,ridge=0.):
    f=lambda x:-(lambda a:(a-np.log(np.exp(a-a.max(1,keepdims=True)).sum(1,keepdims=True))-a.max(1,keepdims=True))[r_(len(w)),w].mean())(sum(c*x_ for c,x_ in zip(x,X))); return minimize(f,[.1,.9]+[0]*(len(X)-2),method="Nelder-Mead").x
di=D.di.values; c=np.digitize(D.h.values,HC[1:-1]); full=np.abs(D.h.values-np.round(D.h.values))<1e-3; good=np.isfinite(Q).all(1)&np.isfinite(po).all(1)&(D.qs.values<np.where(D.kind=="high",1.3,1.8))&(D.qs.values>.8); w=D.w.values
for kind in ("high","lowe"):
    for k in range(len(HC)-1):
        g=(D.kind==kind).values&good&(c==k)&full; X=[L(PM[g]),L(np.clip(Q[g],1e-4,1)),L(po[g])]; ww=w[g]; d=di[g]; n=len(ww)
        if n<500: continue
        blocks=(d//7); res={}
        for nm,use in (("market",[1]),("new+market",[0,1]),("old+market",[2,1]),("all three",[0,1,2])):
            out=np.zeros(n); xs=[]
            for b in np.unique(blocks):
                te=blocks==b; tr=~te&(np.abs(d-7*b-3)>4)
                XX=[X[i] for i in use]
                x=np.array([1.]) if len(use)==1 else fit3([z[tr] for z in XX],ww[tr]); a=sum(cc*z[te] for cc,z in zip(x,XX)); a-=a.max(1,keepdims=True); p=np.exp(a); p/=p.sum(1,keepdims=True); out[te]=-np.log(np.maximum(p[r_(te.sum()),ww[te]],1e-4)); xs.append(x)
            res[nm]=(out,np.mean(xs,0))
        base=res["market"][0]; s=f"{kind} {HC[k]}..{HC[k+1]}: {n} rows, market {base.mean():.3f}"
        for nm in ("new+market","old+market","all three"):
            z=pd.Series(1000*(base-res[nm][0])).groupby(d).mean(); s+=f" | {nm} {1000*(base-res[nm][0]).mean():+.1f} (t {z.mean()/z.std()*len(z)**.5:+.1f}) {res[nm][1].round(2).tolist()}"
        print(s)
