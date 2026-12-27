"""the same table from Kalshi's hourly prices (all days since 25 Oct), to look at the older days before the minute prices are there.  kalgridh.py kind -> kalgridh_KIND"""
import sys; KIND=sys.argv[1]; sys.argv=["x"]
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): from dayeval import *
import sim2
D=load("day_kal2.pkl"); D=D[D.kind==KIND].sort_values(["ev","h"]).reset_index(drop=True); P=chances(D); t=D.tau.values.astype("int64"); first=sim2.B.groupby("ev").t.min(); rec=D.ev.isin(first.index).values&(pd.to_datetime(D.d)>="2026-12-17").values
q=mids(D.ev.values,t); b,a,ok=sim2.quotes(D.ev.values,t); b=np.where(ok&rec[:,None],b,np.nan); a=np.where(ok&rec[:,None],a,np.nan); q=np.where(rec[:,None],(a+b)/2,q)
X=D[["ev","st","kind","d","h","M","mu","sd","sh","fa"]].copy(); X["t"]=t; X["rec"]=rec; X["w"]=meta.w.reindex(X.ev).values
noon=np.array([dt.datetime(x.year,x.month,x.day,11,56,tzinfo=dt.timezone.utc).timestamp() for x in X.d]); good=X.mu.notna().values&X.w.notna().values&(rec|(t<noon)); X=X[good].reset_index(drop=True); X.to_pickle(f"kalgridh_{KIND}.pkl"); np.savez_compressed(f"kalgridh_{KIND}.npz",P=P[good].astype("f4"),b=b[good].astype("f4"),a=a[good].astype("f4"),q=q[good].astype("f4")); print(KIND,len(X),"rows",X.ev.nunique(),"markets",X.d.min(),X.d.max(),"all middles known",np.isfinite(q[good]).all(1).mean().round(3))
