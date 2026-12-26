"""Fit a smooth curve through the 11 prices of a market; does a price that sticks out come back / pay?"""
from base import *
from scipy.special import ndtr
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev").reindex(range(len(E))); z=np.load("panel.npz"); X=z["X"]; H=list(z["H"])
LO=np.array([[b[0] for b in e["b"]] if len(e["b"])==11 else [np.nan]*11 for e in E],float); HI=np.array([[b[1] for b in e["b"]] if len(e["b"])==11 else [np.nan]*11 for e in E],float)
def fit(q,lo,hi,iters=60):
    """two-piece normal (own sd to the left and to the right) by Gauss-Newton on sqrt(p), vectorised over events"""
    n=len(q); c=np.where(lo<=-900,hi-1,np.where(hi>=900,lo+1,(lo+hi)/2)); s=q.sum(1,keepdims=True); p=q/s; m=(p*c).sum(1); sd=np.sqrt((p*(c-m[:,None])**2).sum(1)).clip(.4,8); th=np.stack([m,np.log(sd),np.log(sd)],1); a=np.where(lo<=-900,-1e6,lo-.5); b=np.where(hi>=900,1e6,hi+.5); y=np.sqrt(np.clip(p,0,1))
    def model(t):
        s1,s2=np.exp(t[:,1:2]),np.exp(t[:,2:3]); w1=s1/(s1+s2); 
        def cdf(x): u=x-t[:,:1]; return np.where(u<0,2*w1*ndtr(u/s1),w1+(1-w1)*(2*ndtr(u/s2)-1))
        return np.sqrt(np.clip(cdf(b)-cdf(a),1e-9,1))
    lam=np.full(n,.01); f=model(th); err=((f-y)**2).sum(1)
    for _ in range(iters):
        J=np.stack([(model(th+np.eye(3)[k]*1e-4)-f)/1e-4 for k in range(3)],2); r=y-f; A=np.einsum("nik,nil->nkl",J,J); g=np.einsum("nik,ni->nk",J,r); D=np.einsum("nkk->nk",A); A=A+np.eye(3)[None]*(lam[:,None]*(D+1e-3))[:,None,:]; st=np.linalg.solve(A,g[...,None])[...,0]; st=np.clip(st,-1.5,1.5); t2=th+st; t2[:,1:]=np.clip(t2[:,1:],-2,2.5); f2=model(t2); e2=((f2-y)**2).sum(1); ok=e2<err; th[ok]=t2[ok]; f[ok]=f2[ok]; err[ok]=e2[ok]; lam=np.where(ok,lam*.4,lam*4).clip(1e-6,1e4)
    return f**2,th
if __name__=="__main__":
    w=meta.w.fillna(-1).astype(int).values; kd=meta.kind.values; lgt=lambda p:np.log(np.clip(p,.003,.997)/(1-np.clip(p,.003,.997)))
    for h in (-30,-24,-18,-12,-6,0,6):
        p=X[:,:,H.index(h)]; s=p.sum(1); ev=np.where((kd=="high")&(w>=0)&np.isfinite(s)&(s<1.2)&np.isfinite(LO).all(1))[0]; q=p[ev]/s[ev][:,None]; f,th=fit(q,LO[ev],HI[ev]); y=np.zeros_like(q); y[np.arange(len(ev)),w[ev]]=1; d=q-f; m=(f>.04)&(f<.9); dd,yy,qq,ff=d[m],y[m],q[m],f[m]
        out=[]; 
        for a,b in ((-1,-.05),(-.05,-.03),(-.03,-.015),(-.015,.015),(.015,.03),(.03,.05),(.05,1)):
            i=(dd>a)&(dd<=b); out.append(f"{a:+.3f}..: n {i.sum()} price {qq[i].mean():.2f} won-price {100*(yy[i]-qq[i]).mean():+.1f}c (se {100*yy[i].std()/max(1,i.sum())**.5:.1f})")
        print("hour",h,"events",len(ev),"rms misfit %.3f"%np.sqrt((dd**2).mean())," | ".join(out))
