"""how sure is it that Kalshi adds something?  log score of the winner: Polymarket's price alone (with its own best weight) against price + gap, market by market, fitted on the other days.
kalsig.py kind part [stations out] [grid: kalgrid|kalgridh]"""
import sys; A_=sys.argv; MOD="kalmoveh" if len(A_)>4 and A_[4]=="kalgridh" else "kalmove"; sys.argv=["x",A_[1],A_[2],A_[3] if len(A_)>3 else "-"]; exec(f"from {MOD} import *")
g=lo(P)-lo(q); U=usual(X,g,240); new=g-U; r0=np.isfinite(U).all(1)&(X.t.values%3600==0); d=pd.factorize(X.d)[0]
def soft(b,F,live): u=sum(x*f for x,f in zip(b,F)); u=np.where(live,u,-30.); u-=u.max(1,keepdims=True); e=np.exp(u); return e/e.sum(1,keepdims=True)
for h0,h1 in ((-14,-6),(-6,0),(0,5),(5,9),(9,13),(-14,13)):
    r=r0&(X.h.values>=h0)&(X.h.values<h1)
    if r.sum()<80: continue
    w=X.w.values[r].astype(int); fold=d[r]%5; F=[lo(q)[r],new[r],U[r]]; live=q[r]>.004; n=np.arange(len(w)); s=np.zeros((len(w),3))
    for f in range(5):
        a,b=fold!=f,fold==f
        for j,k_ in enumerate((1,2,3)):
            G=[F[0]] if k_==1 else [F[0],F[1]+F[2]] if k_==2 else F; x,_,_=fit(F[0][a]*0+1/(1+np.exp(-F[0][a])),*( (G[1][a] if k_>1 else F[1][a]*0),(G[2][a] if k_>2 else F[2][a]*0)),w[a],n=k_) ; s[b,j]=-np.log(np.maximum(soft(x,[y[b] for y in G],live[b])[np.arange(b.sum()),w[b]],1e-4))
    T=pd.DataFrame(dict(d=X.d.values[r],a=s[:,0]-s[:,1],b=s[:,0]-s[:,2])); z=T.groupby("d").sum(); m=len(T); t=lambda c:z[c].sum()/np.sqrt(((z[c]-z[c].mean())**2).sum())
    print(f"hours {h0:3d}..{h1:3d}: price alone {s[:,0].mean():.3f}, with the gap {s[:,1].mean():.3f} (t {t('a'):+.1f}, {(z.a>0).mean():.0%} of days better), new and old apart {s[:,2].mean():.3f} (t {t('b'):+.1f})")
