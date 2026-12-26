from base import *
from tapetest import LO,HI,E
from scipy.stats import t as tdist
def train(X,kind,win=60,hl=25):
    """one fit per hour on everything up to 17 December"""
    y=(X.yx-X.fx if kind=="high" else X.yn-X.fn).values; sp=(X.sx if kind=="high" else X.sn).values; f=(X.fx if kind=="high" else X.fn).values
    Z0=np.column_stack([np.ones(len(X)),X.e0.values,X.e3.values,np.clip(X.cur.values-f,-15,15)/10]); cat=sorted(X.st.unique()); code={s:i for i,s in enumerate(cat)}; st=X.st.map(code).values; ns=len(cat); out={}; di=X.di.values; hh=X.h.values; d=di.max()+1
    for h in np.unique(hh):
        tr=np.where((hh==h)&(di>=d-win))[0]; w=.5**((d-di[tr])/hl); A=Z0[tr]; yy=np.clip(y[tr],-9,9); b=np.linalg.solve((A*w[:,None]).T@A+np.diag([.1,5,5,5]),(A*w[:,None]).T@yy); r=yy-A@b
        sw=np.bincount(st[tr],w,ns); sm=np.bincount(st[tr],w*r,ns)/(sw+3); r2=r-sm[st[tr]]; q=np.column_stack([np.ones(len(tr)),sp[tr]]); c=np.linalg.solve((q*w[:,None]).T@q+np.eye(2)*1e-3,(q*w[:,None]).T@(np.abs(r2)*1.2533)); base=np.maximum(q@c,.12); fac=np.sqrt((np.bincount(st[tr],w*(r2/base)**2,ns)+6)/(sw+6)); out[int(h)]=(b,sm,c,fac)
    return out,code
def predict(Y,kind,mod):
    co,code=mod; f=(Y.fx if kind=="high" else Y.fn).values; sp=(Y.sx if kind=="high" else Y.sn).values; mu=np.full(len(Y),np.nan); sg=mu.copy(); Z0=np.column_stack([np.ones(len(Y)),Y.e0.values,Y.e3.values,np.clip(Y.cur.values-f,-15,15)/10]); st=Y.st.map(code).fillna(-1).astype(int).values; hh=np.clip(np.floor(Y.h.values),-29,22).astype(int)
    for h in np.unique(hh):
        i=np.where((hh==h)&(st>=0))[0]; b,sm,c,fac=co[h]; mu[i]=f[i]+Z0[i]@b+sm[st[i]]; sg[i]=np.maximum(c[0]+c[1]*sp[i],.12)*fac[st[i]]
    return mu,sg
def table(Y,meta,scale=1.05,df=7):
    m=meta[meta.w>=-1]; m=m[np.isfinite(LO[m.ev]).all(1)]; Z=m.merge(Y,left_on=["st","date"],right_on=["st","d"]); F=(Z.unit=="F").values; hi=(Z.kind=="high").values; mu=np.where(hi,Z.mu_high,Z.mu_lowe); sg=np.where(hi,Z.sg_high,Z.sg_lowe)*scale; ok=np.isfinite(mu); Z=Z[ok].reset_index(drop=True); F=F[ok]; hi=hi[ok]; mu=mu[ok]; sg=sg[ok]
    mm=np.where(F,mu*1.8+32,mu)[:,None]; ss=np.where(F,sg*1.8,sg)[:,None]; ex=np.where(hi,Z.M,Z.m); exr=half_up(np.where(F,ex*1.8+32+1e-9,ex))[:,None]; none=(np.abs(ex)>=99)[:,None]; exr=np.where(none,np.where(hi[:,None],-999,999),exr); k=np.sqrt((df-2)/df); lo=np.where(LO[Z.ev]<=-900,-998,LO[Z.ev]); h2=np.where(HI[Z.ev]>=900,998,HI[Z.ev])
    le=lambda x:np.where(exr>x,0,tdist.cdf((x+.5-mm)/ss/k,df)); ge=lambda x:np.where(exr<x,0,1-tdist.cdf((x-.5-mm)/ss/k,df)); P=np.where(hi[:,None],le(h2)-le(lo-1),ge(lo)-ge(h2+1)); P=np.clip(P,0,1); return Z,P/np.maximum(P.sum(1,keepdims=True),1e-9)
if __name__=="__main__":
    X=pd.read_pickle("intra.pkl").dropna(subset=["e0","e3","fx","fn","sx","sn"]); X["di"]=[(d-dt.date(2026,10,1)).days for d in X.d]; Y=pd.read_pickle("livei.pkl"); meta=pd.read_pickle("meta.pkl")
    for k in ("high","lowe"): Y["mu_"+k],Y["sg_"+k]=predict(Y,k,train(X,k))
    Z,P=table(Y,meta); np.savez_compressed("livep.npz",P=P.astype("float32")); Z.to_pickle("livez.pkl"); ok=Z.w>=0; w=Z.w.astype(int).values; r=np.arange(len(Z)); ls=np.where(ok,-np.log(np.clip(P[r,np.maximum(w,0)],1e-4,1)),np.nan); s=pd.Series(ls).groupby([Z.kind.values,(np.floor(Z.h/3)*3).values]).mean().unstack(0); print(s.round(3).T.to_string())
