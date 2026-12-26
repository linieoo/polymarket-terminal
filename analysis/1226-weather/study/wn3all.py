"""Google's WeatherNext 3 against the other models at all airports, hours since 16 November, always each model's newest run (nearly no lead)"""
from curve import *
import pickle, gzip
d=json.loads(gzip.open(RAW+"wn3/past.json.gz").read())
t0=int(dt.datetime.fromisoformat(d["t0"]).replace(tzinfo=dt.timezone.utc).timestamp()); MODS,F=pickle.load(open("fc.pkl","rb")); print("old archive's models",MODS); O=hourly(); names=["wn3"]+list(MODS); rows=[]
n=len(next(iter(d["st"].values()))["temperature_2m"]); H=t0+3600*np.arange(n); V={}
for i,s in enumerate(st):
    if s not in d["st"] or s not in F or s not in G: continue
    x=np.full((len(names),n),np.nan); x[0]=[np.nan if v is None else v for v in d["st"][s]["temperature_2m"]]; f=F[s]; u0=int(dt.datetime.fromisoformat(f["t0"]).replace(tzinfo=dt.timezone.utc).timestamp())-f["off"]
    for m in range(len(MODS)):
        j=(H-u0)//3600; ok=(j>=0)&(j<f["n"]); x[m+1][ok]=np.asarray(f["A"][m,0],float)[j[ok]]
    j=(H-T00)//3600; y=np.where((j>=0)&(j<NT),O[i][np.clip(j,0,NT-1)],np.nan); V[s]=(x,y)
def correct(x,y):
    e=y-x; out=np.full(x.shape,np.nan); q=.5**(1/15)
    for h in range(24):
        I=np.arange(h,n,24); s=np.zeros(len(x)); w=np.zeros(len(x))
        for k in I:
            out[:,k]=x[:,k]+s/(w+4); g=np.isfinite(e[:,k]); s=q*s+np.where(g,e[:,k],0); w=q*w+g
    return out
R=[]; X=[]; Yx=[]; day=[]
for s,(x,y) in V.items():
    c=correct(x,y); g=np.arange(n)>=10*24; R.append((s,*np.nanmean(np.abs(c-y)[:,g],1))); X.append(c[:,g]); Yx.append(y[g])
    for dd in pd.date_range(dt.date(2026,11,27),dt.date(2026,12,16)).date:
        a,b=local_day(s,dd); j0,j1=(a-t0+3599)//3600,(b-1-t0)//3600; ot,ov=G[s]; io=(ot>=a)&(ot<b)
        if j1<n and io.sum()>16: day.append((s,dd,ov[io].max(),ov[io].min(),*c[:,j0:j1+1].max(1),*c[:,j0:j1+1].min(1)))
T=pd.DataFrame(R,columns=["st"]+names); print("hourly mean abs error after correction, all airports:",T[names].mean().round(3).to_dict()); T["best"]=T[names].idxmin(axis=1); print("best model by airport:",T.best.value_counts().to_dict())
X=np.concatenate(X,1); Y=np.concatenate(Yx); ok=np.isfinite(X).all(0)&np.isfinite(Y)
from scipy.optimize import nnls
def w8(I): A=np.vstack([X[I][:,ok].T,1e3*np.ones(len(I))]); w,_=nnls(A,np.append(Y[ok],1e3)); return w,np.abs(X[I][:,ok].T@w-Y[ok]).mean()
use=[i for i,m in enumerate(names) if m!="best_match"]; a=w8(use); b=w8([i for i in use if i]); print("best mix with Google",dict(zip([names[i] for i in use],a[0].round(2))),"error",round(a[1],3),"| without",dict(zip([names[i] for i in use if i],b[0].round(2))),round(b[1],3))
D=pd.DataFrame(day,columns=["st","d","mx","mn"]+["mx_"+m for m in names]+["mn_"+m for m in names]); D.to_pickle("wn3day.pkl")
for k in ("mx","mn"):
    print(k,"of the day, mean abs error (after taking out each airport's mean error):",{m:round(float((D[k]-D[f"{k}_{m}"]-(D[k]-D[f"{k}_{m}"]).groupby(D.st).transform("mean")).abs().mean()),3) for m in names})
    Z=np.stack([D[f"{k}_{m}"]+(D[k]-D[f"{k}_{m}"]).groupby(D.st).transform("mean") for m in [names[i] for i in use]],1); g=np.isfinite(Z).all(1); y=D[k].values[g]; Z=Z[g]
    for nm,I in (("with",list(range(Z.shape[1]))),("without",list(range(1,Z.shape[1])))): w,_=nnls(np.vstack([Z[:,I],1e3*np.ones(len(I))]),np.append(y,1e3)); print("   mix",nm,"Google:",dict(zip([[names[i] for i in use][q] for q in I],w.round(2))),"error",round(np.abs(Z[:,I]@w-y).mean(),3))
