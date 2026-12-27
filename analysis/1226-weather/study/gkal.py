"""US cities: does Google's news add to Polymarket's and Kalshi's prices together?  hourly rows since 25 October"""
from gbook import *
from g3f import fit3,L,soft
def fitn(X,w):
    Z=np.stack(X,2).astype(float); r=np.arange(len(w)); x0=np.zeros(len(X)); x0[0]=1.; x=x0.copy(); lam=20.*np.eye(len(x))
    for _ in range(25):
        a=Z@x; a-=a.max(1,keepdims=True); p=np.exp(a); p/=p.sum(1,keepdims=True); m=(p[:,:,None]*Z).sum(1); g=(Z[r,w]-m).sum(0)-lam@(x-x0); H=np.einsum("ij,ijk,ijl->kl",p,Z,Z)-m.T@m+lam; d=np.linalg.solve(H,g); x=x+d
        if np.abs(d).max()<1e-4: break
    return x
for kind in ("high","lowe"):
    X=pd.read_pickle(f"kalgridh_{kind}.pkl"); z=np.load(f"kalgridh_{kind}.npz"); K,q=z["P"],z["q"]; A=pd.read_pickle("gb_ga.pkl"); B=pd.read_pickle("gb_go.pkl"); k=lambda e,t:np.asarray(e).astype("int64")*10**6+(np.asarray(t).astype("int64")-1790000000)//900
    ia=pd.Series(np.arange(len(A[0])),index=k(A[0].ev,A[0].tau)); ib=pd.Series(np.arange(len(B[0])),index=k(B[0].ev,B[0].tau)); ia=ia[~ia.index.duplicated()]; ib=ib[~ib.index.duplicated()]; ja=ia.reindex(k(X.ev,X.t)).values; jb=ib.reindex(k(X.ev,X.t)).values; s=q.sum(1); ok=np.isfinite(ja)&np.isfinite(jb)&np.isfinite(K).all(1)&np.isfinite(q).all(1)&(s>.8)&(s<1.4); X=X[ok].reset_index(drop=True); K=K[ok]; Q=q[ok]/s[ok][:,None]; N=A[1][ja[ok].astype(int)]; O=B[1][jb[ok].astype(int)]; w=X.w.values.astype(int); d=pd.to_datetime(X.d); wk=((d-d.min()).dt.days//7).values; other=X.st.isin(["KLGA","KORD","KDAL"]).values; h=X.h.values; print(kind,len(X),"rows",X.d.min(),X.d.max())
    for nm,c in (("8 cities",~other),("NY Chicago Dallas",other)):
        for h0,h1 in ((-14,0),(0,8),(8,14)):
            g=c&(h>=h0)&(h<h1); n=g.sum()
            if n<400: continue
            Z={"market":[Q],"+Kalshi":[Q,K],"+Google":[Q,N,O],"+both":[Q,K,N,O]}; base=None; out=f"{kind} {nm} {h0}..{h1}: {n} rows"
            for m,P in Z.items():
                P=[L(np.clip(p[g],1e-4,1)) for p in P]; ww=w[g]; b=wk[g]; res=np.zeros(n); xs=[]
                for v in np.unique(b):
                    te=b==v; tr=~te; x0=np.array([1.]+[.1]*(len(P)-1)); Y=[p[tr] for p in P]
                    x=np.array([1.]) if len(P)==1 else fitn(Y,ww[tr]) if "fitn" in globals() else None
                    res[te]=-np.log(np.maximum(soft([p[te] for p in P],x)[np.arange(te.sum()),ww[te]],1e-4)); xs.append(x)
                if m=="market": base=res; out+=f", market {res.mean():.3f}"
                else: e=pd.Series(1000*(base-res)).groupby(X.d.values[g]).mean(); out+=f" | {m} {1000*(base-res).mean():+.1f} (t {e.mean()/e.std()*len(e)**.5:+.1f}) {np.mean(xs,0).round(2).tolist()}"
            print(out)
