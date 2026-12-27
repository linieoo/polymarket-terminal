"""the day's highest / lowest from the corrected curves: walk-forward weights, how long the present error lasts, how far off the rest of the day can be. Writes day.pkl: M so far, mu and sd of what is left, by station, day, hour, kind"""
from curve48 import *
from scipy.optimize import nnls
R=pd.read_pickle("ctab48.pkl"); q=np.load("ctab48.npz"); X,P=q["X"],q["P"]; O=np.load("curves48.npz")["O"]; US=np.array([s[0]=="K" for s in st]); G8=[i for i,m in enumerate(SHORT) if m!="nbm"]; NB=SHORT.index("nbm")
d0=dt.date(2026,10,1); R["di"]=[(d-d0).days for d in R.d]; j=R.j0.values[:,None]+np.arange(25)[None]; ends=(R.a.values+86400-1-T00)//3600; inday=j<=ends[:,None]; Y=np.where(inday&(j<NT),O[R.si.values[:,None],np.minimum(j,NT-1)],np.nan); tm=T00+j*3600.
up=(tm-R.tl.values[:,None])/3600.; left=(tm>R.tau.values[:,None]-480)&inday      # hours of the day whose reports are not known yet
# the hour that is running: its full hour may lie before tau, the report between comes later -> the first value left also counts the present temperature
REG=np.where(US[R.si.values],1,0); LC=np.digitize(R.h.values,[-24,-12,0])       # classes of lead: -36..-25, -24..-13, -12..-1, 0..22
def lsq(g,mods,ridge):
    """g: rows x hours to use"""
    ok=g&np.isfinite(Y)&np.isfinite(X[:,mods]).all(1); y=Y[ok]; x=np.stack([X[:,m][ok] for m in mods],1); k=len(mods)
    if len(y)<3000: return np.full(k,1/k)
    c=x.mean(1); Z=x-c[:,None]; n=len(y); S=Z.T@Z/n; lam=ridge*np.trace(S)/k*np.eye(k); t=Z.T@(y-c)/n+lam@np.full(k,1/k); L=np.linalg.cholesky(S+lam); w,_=nnls(np.vstack([L.T,1e2*np.ones(k)]),np.concatenate([np.linalg.solve(L,t),[1e2]])); return w
PH=lambda u,p:p[0]+p[1]*np.exp(-np.maximum(u,0)/p[2])
def step(tr,te,ridge=.15,verbose=False):
    """fit on the rows tr, predict the rows te"""
    out={}; W=np.zeros((2,4,len(SHORT)))
    for l in range(4):
        W[0,l,G8]=lsq((tr&(LC==l))[:,None]&left,G8,ridge); m=G8+[NB]; W[1,l,m]=lsq((tr&(LC==l)&(REG==1))[:,None]&left,m,ridge*3)
    w=W[REG,LC]                                                                  # row -> weights
    def mix(x,w):
        f=np.isfinite(x); ww=w.reshape(w.shape+(1,)*(x.ndim-2))*f; return np.nansum(np.where(f,x,0)*ww,1)/np.maximum(ww.sum(1),1e-9)*np.where(ww.sum(1)>.3,1,np.nan)
    c=mix(X,w); e0,e3=mix(P[:,:,:1],w)[:,0],mix(P[:,:,1:],w)[:,0]; e0=np.nan_to_num(e0); e3=np.nan_to_num(e3)
    # life of the present error: e = share x now + rest x mean of 3 h, one curve in time each
    from scipy.optimize import least_squares
    g=tr[:,None]&left&np.isfinite(Y)&np.isfinite(c); r,k=np.where(g); s=np.random.default_rng(1).choice(len(r),min(len(r),200000),replace=False); r,k=r[s],k[s]; y=(Y-c)[r,k]; u=up[r,k]; f=least_squares(lambda p:np.clip(y-PH(u,p[:3])*e0[r]-PH(u,[p[3],p[4],p[2]])*e3[r],-6,6),[.05,.8,3.,.2,-.1]).x
    c2=c+PH(up,f[:3])*e0[:,None]+PH(up,[f[3],f[4],f[2]])*e3[:,None]; c2=np.where(left,c2,np.nan); out["W"],out["f"]=W,f
    P2=X+(PH(up,f[:3])*e0[:,None]+PH(up,[f[3],f[4],f[2]])*e3[:,None])[:,None]
    pred={}
    for kind,fx,y in (("high",np.nanmax,R.rx.values),("lowe",np.nanmin,R.rn.values)):
        mu=np.where(np.isfinite(c2).any(1),fx(np.where(np.isfinite(c2).any(1)[:,None],c2,0),1),np.nan); each=fx(np.where(left[:,None],P2,np.nan)[:,G8],2); sp=np.nanstd(each,1)
        # the last report itself: the temperature between now and the next full hour starts from it
        d=y-mu; ok=tr&np.isfinite(d)&np.isfinite(sp); sh=np.zeros(71); c0=np.zeros(71); c1=np.zeros(71); hh=R.h.values+48
        for h in range(71):
            q=ok&(np.abs(hh-h)<=1)
            if q.sum()<150: sh[h]=np.nan; continue
            x=np.clip(d[q],-8,8); z=np.column_stack([np.ones(q.sum()),sp[q]]); sh[h]=np.mean(x) if h<42 else np.median(x)*.5+np.mean(x)*.5; a=np.abs(x-sh[h])*1.2533; b,_=nnls(np.vstack([z,[[3,0],[0,3]]]),np.concatenate([a,[3*a.mean()*.7,3*.3]])); c0[h],c1[h]=b
        bad=np.isnan(sh); idx=np.arange(71)
        if bad.any() and (~bad).any(): sh,c0,c1=(np.interp(idx,idx[~bad],x[~bad]) for x in (sh,c0,c1))
        mu2=mu+sh[hh]; sd=np.maximum(c0[hh]+c1[hh]*np.nan_to_num(sp),.12)
        pred[kind]=(mu2,sd); out[kind]=(sh,c0,c1)
    if verbose: print("weights",{l:dict(zip([SHORT[m] for m in G8],W[0,l,G8].round(2))) for l in range(4)},"\n in the US",{l:dict(zip(SHORT,W[1,l].round(2))) for l in (1,3)},"\n error life",f.round(2))
    return pred,out
def station_fix(D,half=20.,n0=4.):
    """what each station still does on top: its mean error and its size, from days that are over (by station, kind, hour class)"""
    D=D.sort_values(["kind","si","h","di"]).copy(); q=.5**(1/half); e=(D.y-D.mu).values; z=e/D.sd.values; key=(D.kind!="high").values.astype(int)*10**6+D.si.values*1000+D.h.values+48; di=D.di.values; sh=np.zeros(len(D)); fa=np.ones(len(D)); lag=np.where(D.h.values>=0,1,2)
    s=w=v=0.; prev=None; last=0; buf=[]
    for i in range(len(D)):
        if key[i]!=prev: s=w=v=0.; prev=key[i]; buf=[]; last=di[i]
        dd=di[i]-last; f=q**dd; s*=f; w*=f; v*=f; last=di[i]
        while buf and buf[0][0]<=di[i]-lag[i]:
            _,a,b=buf.pop(0); s+=a; v+=b; w+=1
        sh[i]=s/(w+n0); fa[i]=np.sqrt((v+8)/(w+8))
        if np.isfinite(e[i]): buf.append((di[i],np.clip(e[i],-6,6),min(z[i]**2,16)))
    D["sh"]=sh; D["fa"]=fa; return D
if __name__=="__main__":
    t=time.time(); lo,hi=R.di.min(),R.di.max(); first=max(lo+(hi-lo)//3,min(24,lo+4)); parts=[]; every=14 if hi-lo>40 else 4
    for s in range(first,hi+1,every):
        tr=(R.di<s-1).values; te=((R.di>=s)&(R.di<s+every)).values
        if not te.any(): continue
        pred,o=step(tr,te,verbose=s+every>hi)
        for k in ("high","lowe"):
            mu,sd=pred[k]; g=te&np.isfinite(mu); x=R[g][["si","d","di","h","tau","a"]].copy(); x["kind"]=k; x["mu"]=mu[g]; x["sd"]=sd[g]; x["y"]=(R.rx if k=="high" else R.rn).values[g]; x["M"]=(R.M if k=="high" else R.m).values[g]; x["D"]=(R.mx if k=="high" else R.mn).values[g]; parts.append(x)
    D=station_fix(pd.concat(parts)); D["st"]=np.array(st)[D.si.values]; D.to_pickle("day48.pkl"); print(len(D),round(time.time()-t),"s")
    for k in ("high","lowe"):
        g=D[D.kind==k]; f=np.fmax if k=="high" else np.fmin; a=(g.D-f(g.M,g.mu)).abs(); b=(g.D-f(g.M,g.mu+g.sh)).abs(); z=(g.y-g.mu-g.sh)/(g.sd*g.fa); T=pd.DataFrame(dict(plain=a.groupby(g.h).mean(),station=b.groupby(g.h).mean(),z=z.groupby(g.h).std(),bias=(g.y-g.mu).groupby(g.h).mean(),sd=(g.sd*g.fa).groupby(g.h).mean(),n=g.groupby("h").size())); print(k,"mean abs error of the day's",k,"by local hour"); print(T.iloc[::3].round(2).T.to_string())
