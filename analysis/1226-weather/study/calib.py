from base import *
pd.set_option("display.width",260); pd.set_option("display.max_columns",40)
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev").reindex(range(len(E))); z=np.load("panel.npz"); X=z["X"]; H=z["H"]
hi=(meta.kind=="high").values&(meta.w>=0).values; w=meta.w.fillna(-1).astype(int).values; d=meta.date.values; first=np.array([isinstance(q,dt.date) and q<dt.date(2026,11,9) for q in d])
b=[0,.01,.02,.04,.07,.1,.15,.2,.25,.3,.35,.4,.5,.6,.7,.8,.9,.96,1]
for h in (-24,-18,-12,-6,0,6,8,10,12,14):
    k=int(np.where(H==h)[0][0]); p=X[:,:,k]; ok=hi&(np.isfinite(p).sum(1)==11)&(np.nansum(p,1)<1.2); ev=np.where(ok)[0]
    P=p[ev]; Y=np.zeros_like(P); Y[np.arange(len(ev)),w[ev]]=1; f=first[ev]
    df=pd.DataFrame(dict(p=P.ravel(),y=Y.ravel(),f=np.repeat(f,11),e=np.repeat(ev,11))); df["b"]=pd.cut(df.p,b)
    g=df.groupby("b",observed=True).agg(n=("p","size"),p=("p","mean"),y=("y","mean")); g["diff_c"]=100*(g.y-g.p); g["se"]=100*np.sqrt(g.y*(1-g.y)/g.n)
    a=df[df.f].groupby("b",observed=True).agg(p=("p","mean"),y=("y","mean")); c=df[~df.f].groupby("b",observed=True).agg(p=("p","mean"),y=("y","mean")); g["d1"]=100*(a.y-a.p); g["d2"]=100*(c.y-c.p)
    print(f"\nhour {h}: {len(ev)} events"); print(g.round(3)[["n","p","y","diff_c","se","d1","d2"]].T.round(2).to_string())
