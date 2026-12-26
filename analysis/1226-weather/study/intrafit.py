from base import *
X=pd.read_pickle("intra.pkl"); X=X.dropna(subset=["e0","e3","fx","fn","sx","sn"]); X["di"]=[(d-dt.date(2026,10,1)).days for d in X.d]
def fit(X,kind,win=60,hl=25):
    """walk-forward: mean and sd of the extreme of the hours that are left"""
    y=(X.yx-X.fx if kind=="high" else X.yn-X.fn).values; sp=(X.sx if kind=="high" else X.sn).values; mu=np.full(len(X),np.nan); sg=mu.copy(); f=(X.fx if kind=="high" else X.fn).values
    Z0=np.column_stack([np.ones(len(X)),X.e0.values,X.e3.values,np.clip(X.cur.values-f,-15,15)/10]); st=X.st.astype("category").cat.codes.values; ns=st.max()+1; coef={}
    hh=X.h.values; di=X.di.values
    for h in np.unique(hh):
        I=np.where(hh==h)[0]; I=I[np.argsort(di[I],kind="stable")]; D=di[I]; lag=1 if h>=0 else 2
        for d in range(12,int(D.max())+1):
            te=I[np.searchsorted(D,d):np.searchsorted(D,d,side="right")]; tr=I[np.searchsorted(D,d-win):np.searchsorted(D,d-lag,side="right")]
            if len(te)==0 or len(tr)<250: continue
            w=.5**((d-di[tr])/hl); A=Z0[tr]; yy=np.clip(y[tr],-9,9); 
            b=np.linalg.solve((A*w[:,None]).T@A+np.diag([.1,5,5,5]),(A*w[:,None]).T@yy); r=yy-A@b
            sw=np.bincount(st[tr],w,ns); sm=np.bincount(st[tr],w*r,ns)/(sw+3); r2=r-sm[st[tr]]                 # what each station does on top
            q=np.column_stack([np.ones(len(tr)),sp[tr]]); c=np.linalg.solve((q*w[:,None]).T@q+np.eye(2)*1e-3,(q*w[:,None]).T@(np.abs(r2)*1.2533)); base=np.maximum(q@c,.12)
            v=np.bincount(st[tr],w*(r2/base)**2,ns); fac=np.sqrt((v+6)/(sw+6))
            mu[te]=f[te]+Z0[te]@b+sm[st[te]]; sg[te]=np.maximum(c[0]+c[1]*sp[te],.12)*fac[st[te]]; coef[h]=b
    return mu,sg,coef
if __name__=="__main__":
    for kind in ("high","lowe"):
        mu,sg,co=fit(X,kind); X["mu_"+kind]=mu; X["sg_"+kind]=sg; y=(X.yx if kind=="high" else X.yn)
        ex=np.maximum(X.M,mu) if kind=="high" else np.minimum(X.m,mu); tr=X.dx if kind=="high" else X.dn; ok=np.isfinite(mu); g=X[ok].assign(e=(y-mu)[ok].abs(),z=((y-mu)/sg)[ok],ee=(tr-ex)[ok].abs()).groupby("h"); 
        t=pd.DataFrame(dict(mae_rest=g.e.mean(),zsd=g.z.std(),mae_final=g.ee.mean())); t["b_now"]=[co[h][1] for h in t.index]; t["b_3h"]=[co[h][2] for h in t.index]; print(kind); print(t.iloc[::3].round(2).T.to_string())
    X.to_pickle("intrap.pkl")
