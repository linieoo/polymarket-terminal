import sys; sys.argv=['x','high']
from newsreact import *
r=int(dt.datetime(2026,12,21,12,tzinfo=dt.timezone.utc).timestamp()); y=meta[(meta.kind=="high")&(meta.date==dt.date(2026,12,22))]
q=mids(y.index.values,np.full(len(y),r+4*3600)); print("nan share by range",np.isnan(q).mean(0).round(2)); i=np.where(np.isnan(q).any(1))[0][:4]; print(q[i].round(2)); print(np.nansum(q,1).round(2))
b=B[(B.ev==y.index.values[i[0]])]; print(b.groupby("mk").t.agg(["min","max","size"]).assign(first=lambda x:pd.to_datetime(x["min"],unit="s"),last=lambda x:pd.to_datetime(x["max"],unit="s")).to_string())
