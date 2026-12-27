"""is Kalshi's translated opinion right on average at every hour?  error of its mean against the reports' final extreme, by local hour, and how wide it should be.  kalz.py kind"""
import sys; KIND=sys.argv[1]; sys.argv=["x"]
import pandas as pd,numpy as np
X=pd.read_pickle(f"kalgrid_{KIND}.pkl"); K=pd.read_pickle("day_kal2.pkl"); D=K.drop_duplicates(["st","kind","d"]).set_index(["st","kind","d"]).D; X["D"]=D.reindex(pd.MultiIndex.from_arrays([X.st,X.kind,X.d])).values; X=X[X.D.notna()&(X.t%1800==0)]
f=max if KIND=="high" else min
X["best"]=np.where(X.M.notna(),np.maximum(X.mu,X.M) if KIND=="high" else np.minimum(X.mu,X.M),X.mu); X["err"]=X.D-X.best; X["e0"]=X.D-X.mu; X["hb"]=(np.floor(X.h/2)*2).astype(int)
for nm,g in (("nine",X[~X.st.isin(["KLGA","KORD"])]),("New York",X[X.st=="KLGA"]),("Chicago",X[X.st=="KORD"])):
    if len(g): print(KIND,nm,g.ev.nunique(),"markets"); print(g.groupby("hb").apply(lambda x:pd.Series(dict(n=x.ev.nunique(),bias=x.e0.mean(),bias_seen=x.err.mean(),rmse=np.sqrt((x.err**2).mean()),said=np.sqrt((x.sd**2).mean()),z=np.sqrt(((x.e0/x.sd)**2).mean()))),include_groups=False).round(2).T.to_string())
