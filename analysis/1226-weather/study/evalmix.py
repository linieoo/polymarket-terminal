"""our mix against the market: log scores, the best weights (fitted on one half, tested on the other), then money: assumed half spreads on the price series, real offers since 18 December"""
from base import *
from scipy.optimize import minimize
from cmpm import probs, LO, HI, F
from newsreact import mids, E, meta
import sim2
C=pd.read_pickle(sys.argv[1] if len(sys.argv)>1 and sys.argv[1].endswith("pkl") else "emos2.pkl"); fee=lambda c:.01*c*(1-c); w=meta.w; EVS={k:meta[(meta.kind==kd)&meta.w.notna()&meta.st.notna()] for k,kd in (("mx","high"),("mn","lowe"))}
def data(k,h):
    g=C[k]; g=g[(g.h==h)&g.mu.notna()]; key={(s,d):(m,sd) for s,d,m,sd in zip(g.st,g.d,g.mu,g.sg)}; x=EVS[k]; x=x[[(s,d) in key and np.isfinite(LO[i]).all() for i,s,d in zip(x.index,x.st,x.date)]]; ev=x.index.values; v=np.array([key[s,d] for s,d in zip(x.st,x.date)]); q=mids(ev,(x.t0+h*3600).values.astype("int64")); return x,ev,v[:,0],v[:,1],q
def pool(pm,q,x):
    a=x[0]*np.log(pm)+x[1]*np.log(q); a-=a.max(1,keepdims=True); p=np.exp(a); return p/p.sum(1,keepdims=True)
def fit(pm,q,W):
    r=np.arange(len(W)); f=minimize(lambda x:-np.log(np.maximum(pool(pm,q,x)[r,W],1e-9)).mean(),[.3,.8],method="Nelder-Mead"); return f.x,f.fun
if __name__=="__main__":
    for k in ("mx","mn"):
        print("\n==",{"mx":"HIGHEST","mn":"LOWEST"}[k])
        for h in (-36,-30,-24,-18,-12,-6,0):
            x,ev,mu,sg,q=data(k,h); s=q.sum(1); ok=np.isfinite(s)&(s<(1.25 if k=="mx" else 2.2))&(s>.85)
            if ok.sum()<80: print("hour",h,"only",ok.sum()); continue
            ev,mu,sg,q,s,d=ev[ok],mu[ok],sg[ok],q[ok],s[ok],x.date.values[ok]; W=w[ev].astype(int).values; r=np.arange(len(ev)); q0=q; q=np.clip(q/s[:,None],1e-4,1)
            best=min((-np.log(probs(mu,np.maximum(sg*c,.3),ev)[r,W]).mean(),c) for c in (.7,.8,.9,1.,1.1,1.25)); pm=probs(mu,np.maximum(sg*best[1],.3),ev); half=d<np.sort(d)[len(d)//2]; xa,_=fit(pm[half],q[half],W[half]); xb,_=fit(pm[~half],q[~half],W[~half]); p=np.where(half[:,None],pool(pm,q,xb),pool(pm,q,xa)); one=lambda a:-np.log(np.maximum(a[r,W],1e-6)).mean()
            sh=np.where(half[:,None],pool(pm,q,[0,fit(np.ones_like(q),q[~half] if False else q,W)[0][1]]),pool(pm,q,[0,1.1])); n=len(ev)
            print(f"hour {h}: n {n} | score: model {one(pm):.3f}, market {one(q):.3f}, both {one(p):.3f} (gain {1000*(one(q)-one(p)):.0f}/1000, {2*n*(one(q)-one(p)):.0f} chi2) | weights model/market: {xa[0]:.2f}/{xa[1]:.2f} and {xb[0]:.2f}/{xb[1]:.2f}; width x{best[1]}")
            # money at the middle plus half a usual spread
            hs=.02 if k=="mx" else .06; out=[]
            for e in (.02,.04,.06,.1):
                L=[]
                for yes in (1,0):
                    pr=p if yes else 1-p; c=(q0 if yes else 1-q0)+hs; g=(pr-c-fee(c)>=e)&(c>.03)&(c<.95); a,b=np.where(g); win=(W[a]==b)==bool(yes); L.append(pd.DataFrame(dict(e=win-c[g]-fee(c[g]),c=c[g],d=d[a])))
                L=pd.concat(L); 
                if len(L)>20: dd=L.assign(r=L.e/L.c).groupby("d").r.sum(); out.append(f"edge {e}: n {len(L)} {100*L.e.mean():+.1f}c, {100*(L.e/L.c).mean():+.0f}% (t {dd.mean()/dd.std()*len(dd)**.5:.1f})")
            print("      at the middle +%.0fc: "%(100*hs)+" | ".join(out))
            # real offers
            t=(meta.t0[ev].values+h*3600).astype("int64"); b,a,has=sim2.quotes(ev,t+60); g0=has.all(1)&(d>=dt.date(2026,12,18)); out=[]
            for e in (.02,.04,.06,.1):
                L=[]
                for yes in (1,0):
                    pr=p if yes else 1-p; c=a if yes else 1-b; g=(pr-c-fee(c)>=e)&(c>.03)&(c<.95)&g0[:,None]; i,j=np.where(g); win=(W[i]==j)==bool(yes); L.append(pd.DataFrame(dict(e=win-c[g]-fee(c[g]),c=c[g],d=d[i])))
                L=pd.concat(L); 
                if len(L)>8: out.append(f"edge {e}: n {len(L)} paid {L.c.mean():.2f} {100*L.e.mean():+.1f}c (se {100*L.e.std()/len(L)**.5:.1f}), {100*(L.e/L.c).mean():+.0f}%")
            print("      real offers since 18 Dec: "+" | ".join(out))
