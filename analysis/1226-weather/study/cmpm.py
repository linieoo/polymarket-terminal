from base import *
from scipy.stats import norm, t as tdist
from scipy.optimize import minimize
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev").reindex(range(len(E))); z=np.load("panel.npz"); X=z["X"]; H=list(z["H"])
LO=np.array([[b[0] for b in e["b"]] if len(e["b"])==11 else [np.nan]*11 for e in E],float); HI=np.array([[b[1] for b in e["b"]] if len(e["b"])==11 else [np.nan]*11 for e in E],float); F=np.array([e["unit"]=="F" for e in E])
def probs(mu,sg,ev,df=8):
    """chance of each range: whole degrees after rounding; the forecast is in degrees C"""
    m=np.where(F[ev],mu*1.8+32,mu); s=np.where(F[ev],sg*1.8,sg); lo=np.where(LO[ev]<=-900,-1e9,LO[ev]-.5); hi=np.where(HI[ev]>=900,1e9,HI[ev]+.5); c=np.sqrt((df-2)/df)
    p=tdist.cdf((hi-m[:,None])/s[:,None]/c,df)-tdist.cdf((lo-m[:,None])/s[:,None]/c,df); return np.clip(p,1e-4,1)
if __name__=="__main__":
    w=meta.w.fillna(-1).astype(int).values
    for kind,k in (("high","mx"),("lowe","mn")):
        for l,hs in ((1,(-24,-18,-12,-6,0,6)),(2,(-36,-30,-24)),(0,(0,6))):
            o=pd.read_pickle(f"emos_{k}{l}.pkl"); key={(a,b):(c,d) for a,b,c,d in zip(o.st,o.d,o.mu,o.sg)}
            ev=np.array([i for i in range(len(E)) if meta.kind[i]==kind and w[i]>=0 and (meta.st[i],meta.date[i]) in key and np.isfinite(LO[i]).all()]); mu=np.array([key[meta.st[i],meta.date[i]][0] for i in ev]); sg=np.array([key[meta.st[i],meta.date[i]][1] for i in ev])
            PM=probs(mu,sg,ev); 
            for h in hs:
                q=X[ev,:,H.index(h)]; s=q.sum(1); ok=np.isfinite(s)&(s<(1.15 if kind=="high" else 1.6)); q=np.clip(q[ok]/s[ok][:,None],1e-4,1); pm=PM[ok]; e=ev[ok]; W=w[e]; d=np.array([meta.date[i] for i in e]); n=len(e)
                if n<100: print(kind,"lead",l,"hour",h,"only",n); continue
                r=np.arange(n); half=d<np.sort(d)[n//2]
                def nl(x,I):
                    a=x[0]*np.log(pm[I])+x[1]*np.log(q[I]); a-=a.max(1,keepdims=True); return -(a[np.arange(I.sum()),W[I]]-np.log(np.exp(a).sum(1))).mean()
                f=minimize(nl,[.3,.7],args=(half,),method="Nelder-Mead").x; f2=minimize(nl,[.3,.7],args=(~half,),method="Nelder-Mead").x
                a=lambda x:nl(x,~half)
                print(kind,"lead",l,"hour",h,"n",n,"| log score, model %.3f market %.3f |"%(-np.log(pm[r,W]).mean(),-np.log(q[r,W]).mean()),"fit on 1st half: model %.2f market %.2f; on the 2nd: %.2f %.2f |"%(*f,*f2),"2nd half: market %.4f mix %.4f (model %.3f)"%(a([0,1]),a(f),a([1,0])))
