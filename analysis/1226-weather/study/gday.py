"""the day's highest / lowest with Google's model, always learned from earlier days only.  gday.py G OUT.pkl alone|mix|share=0.6
alone: Google's curve and its own spread; mix: weights fitted together with the nine others; share: so much of Google, the rest the others' fitted mix (what the bots do now)"""
from curve import *
from scipy.optimize import nnls, least_squares
import day as old
PH=old.PH; DF=59
def rows(g,mode):
    R=pd.read_pickle(g+".pkl"); z=np.load(g+".npz"); X,P=z["X"],z["P"]; N=["google"]; XX=X[:,None,0]; PP=P[:,None]
    j=np.arange(25)[None]; SP=np.full((len(R),2),np.nan)      # Google's own spread at the hour of its highest and lowest, hours still to come only
    ends=(R.a.values+86400-1-T00)//3600; J=R.j0.values[:,None]+j; tm=T00+J*3600.; left=(tm>R.tau.values[:,None]-480)&(J<=ends[:,None]); m=np.where(left,X[:,0],np.nan); sd=(X[:,3]-X[:,1])/2.563; ok=np.isfinite(m).any(1); r=np.where(ok)[0]
    SP[r,0]=sd[r,np.nanargmax(m[r],1)]; SP[r,1]=sd[r,np.nanargmin(m[r],1)]
    if mode!="alone":
        Q=pd.read_pickle("ctab.pkl"); q=np.load("ctab.npz"); key={k:i for i,k in enumerate(zip(Q.si,Q.d,Q.h))}; i=np.array([key.get(k,-1) for k in zip(R.si,R.d,R.h)]); g_=i>=0; R=R[g_].reset_index(drop=True); i=i[g_]; XX=np.concatenate([q["X"][i],X[g_][:,None,0]],1); PP=np.concatenate([q["P"][i],P[g_][:,None]],1); SP=SP[g_]; left=left[g_]; N=SHORT+["google"]
    R["di"]=[(d-dt.date(2026,10,1)).days for d in R.d]; return R,XX,PP,SP,left,N
def run(g,mode,every=7,first=None,verbose=True):
    R,X,P,SP,left,N=rows(g,mode); O=np.load("curves.npz")["O"]; J=R.j0.values[:,None]+np.arange(25)[None]; Y=np.where(left&(J<NT),O[R.si.values[:,None],np.minimum(J,NT-1)],np.nan); up=(T00+J*3600.-R.tl.values[:,None])/3600.; LC=np.digitize(R.h.values,[-24,-12,0]); us=np.array([s[0]=="K" for s in st])[R.si.values]; gi=len(N)-1; hh=R.h.values+36; parts=[]
    base=[i for i,m in enumerate(N) if m not in ("nbm","google")]; nb=N.index("nbm") if "nbm" in N else None
    def lsq(sel,mods,ridge):
        ok=sel[:,None]&left&np.isfinite(Y)&np.isfinite(X[:,mods]).all(1); y=Y[ok]; x=np.stack([X[:,m][ok] for m in mods],1); k=len(mods); w0=np.full(k,1/k)
        if len(y)<3000: return w0
        c=x.mean(1); Z=x-c[:,None]; n=len(y); S=Z.T@Z/n; lam=ridge*np.trace(S)/k*np.eye(k); t=Z.T@(y-c)/n+lam@w0; L=np.linalg.cholesky(S+lam); return nnls(np.vstack([L.T,1e2*np.ones(k)]),np.concatenate([np.linalg.solve(L,t),[1e2]]))[0]
    lo,hi=R.di.min(),R.di.max(); first=first or lo+12
    for s in range(first,hi+1,every):
        tr,te=(R.di<s-1).values,((R.di>=s)&(R.di<s+every)).values
        if not te.any(): continue
        W=np.zeros((2,4,len(N)))
        for l in range(4):
            for u in (0,1):
                if mode=="alone": W[u,l,0]=1; continue
                mods=base+([nb] if u else [])+([gi] if mode=="mix" else []); w=lsq(tr&(LC==l)&(us if u else True),mods,.15*(3 if u else 1))
                if mode=="mix": W[u,l,mods]=w
                else: sh=float(mode.split("=")[1]); W[u,l,mods]=w*(1-sh); W[u,l,gi]=sh
        w=W[us.astype(int),LC]
        def mix(x):
            f=np.isfinite(x); ww=w.reshape(w.shape+(1,)*(x.ndim-2))*f; q=ww.sum(1); return np.where(q>.3,np.where(f,x,0).__mul__(ww).sum(1)/np.maximum(q,1e-9),np.nan)
        c=mix(X); e0,e3=(np.nan_to_num(mix(P[:,:,k:k+1])[:,0]) for k in (0,1)); G_=tr[:,None]&left&np.isfinite(Y)&np.isfinite(c); r,k=np.where(G_); q=np.random.default_rng(1).choice(len(r),min(len(r),150000),replace=False); r,k=r[q],k[q]; y=(Y-c)[r,k]; u=up[r,k]
        f=least_squares(lambda p:np.clip(y-PH(u,p[:3])*e0[r]-PH(u,[p[3],p[4],p[2]])*e3[r],-6,6),[.05,.8,3.,.2,-.1]).x; echo=PH(up,f[:3])*e0[:,None]+PH(up,[f[3],f[4],f[2]])*e3[:,None]; c2=np.where(left,c+echo,np.nan); some=np.isfinite(c2).any(1)
        for kk,(kind,fx,y) in enumerate((("high",np.nanmax,R.rx.values),("lowe",np.nanmin,R.rn.values))):
            mu=np.where(some,fx(np.where(some[:,None],c2,0),1),np.nan); a=SP[:,kk]; z=[np.ones(len(R)),np.nan_to_num(a,nan=np.nanmean(a))]
            if mode!="alone": each=np.where(left[:,None],X+echo[:,None],np.nan)[:,base]; z.append(np.nan_to_num(np.nanstd(fx(each,2),1)))
            z=np.stack(z,1); d=y-mu; ok=tr&np.isfinite(d); sh=np.full(DF,np.nan); cf=np.zeros((DF,z.shape[1]))
            for h in range(DF):
                q=ok&(np.abs(hh-h)<=1)
                if q.sum()<150: continue
                x=np.clip(d[q],-8,8); sh[h]=np.mean(x) if h<30 else np.median(x)*.5+np.mean(x)*.5; e=np.abs(x-sh[h])*1.2533; k=z.shape[1]; m=e.mean(); zz=z[q]; pr=3*np.sqrt(k); cf[h],_=nnls(np.vstack([zz,pr*np.diag(zz.mean(0))]),np.concatenate([e,pr*np.full(k,m/k)]))
            bad=np.isnan(sh); I=np.arange(DF)
            if bad.any() and (~bad).any(): sh=np.interp(I,I[~bad],sh[~bad]); cf=np.stack([np.interp(I,I[~bad],cf[~bad,m]) for m in range(cf.shape[1])],1)
            sd=np.maximum((cf[hh]*z).sum(1),.12); gg=te&np.isfinite(mu); x=R[gg][["si","d","di","h","tau","a","age"]].copy(); x["kind"]=kind; x["mu"]=(mu+sh[hh])[gg]; x["sd"]=sd[gg]; x["y"]=y[gg]; x["M"]=(R.M if kk==0 else R.m).values[gg]; x["D"]=(R.mx if kk==0 else R.mn).values[gg]; parts.append(x)
    if verbose: print("last fit | weights",{l:{N[m]:round(float(W[0,l,m]),2) for m in np.argsort(-W[0,l])[:5] if W[0,l,m]>.02} for l in range(4)},"| error life",f.round(2),"| spread",{h-36:cf[h].round(2).tolist() for h in (6,24,36,44,50)})
    D=old.station_fix(pd.concat(parts)); D["st"]=np.array(st)[D.si.values]; return D
def report(D,name):
    for k in ("high","lowe"):
        g=D[D.kind==k]; f=np.fmax if k=="high" else np.fmin; b=(g.D-f(g.M,g.mu+g.sh)).abs(); z=(g.y-g.mu-g.sh)/(g.sd*g.fa); T=pd.DataFrame(dict(error=b.groupby(g.h).mean(),z=z.groupby(g.h).std())); print(f"{name} {k}: days {g.d.min()} to {g.d.max()}, mean abs error by local hour",{int(h):round(float(T.error[h]),2) for h in range(-36,23,4) if h in T.index},"| z",round(float(z.std()),2))
if __name__=="__main__":
    t0=time.time(); D=run(sys.argv[1],sys.argv[3]); D.to_pickle(sys.argv[2]); report(D,sys.argv[3]); print(len(D),round(time.time()-t0),"s")
