from base import *
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev"); z=np.load("panel.npz"); X=z["X"]; H=z["H"]
s=np.nansum(X,1); n=(~np.isnan(X)).sum(1); m=meta.reindex(range(len(E))); m["mon"]=[str(d)[:7]+("a" if d.day<16 else "b") if isinstance(d,dt.date) else "" for d in m.date]
for h in (-24,-12,0,6,12):
    k=int(np.where(H==h)[0][0]); m["s"]=np.where(n[:,k]==11,s[:,k],np.nan); g=m.groupby(["kind","unit","mon"]).s.agg(["count","median",lambda x:(x<1.15).mean()]); g.columns=["n","median","share<1.15"]; print("\nhour",h); print(g.unstack().round(2).to_string())
