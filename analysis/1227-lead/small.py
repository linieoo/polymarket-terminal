"""what small twins bring in dollars: the first cheap buys of every side, at most $20 a side, never more than was really traded"""
import pandas as pd, numpy as np
R=pd.read_pickle("rain.pkl"); R=R[(R.c>.02)&(R.c<.98)&(R.wide<=.1)].assign(m=lambda x:x.k+x.city); Z=pd.read_pickle("gas.pkl").assign(m=lambda x:x.k+x.l)
for nm,x in (("rain",R),("gas",Z)):
    for e in (.02,.04):
        y=x[x.e>=e].sort_values("ts"); y=y.assign(usd2=y["size"]*y.c); y["cum"]=y.groupby(["m","yes"]).usd2.cumsum(); y["take"]=np.clip(20-(y["cum"]-y.usd2),0,y.usd2); y=y[y["take"]>0]; n=y["take"]/y.c; pn=n*y.pnl; d=pn.groupby(y.k).sum(); days=x.k.nunique(); print(nm,f"from {100*e:.0f}c: {len(y)/days:.1f} buys a day, ${y['take'].sum()/days:.0f} a day, profit ${pn.sum()/days:+.1f} a day ({100*pn.sum()/y['take'].sum():+.0f}%), up {(d>0).sum()} of {days} days, t {d.reindex(x.k.unique()).fillna(0).mean()/d.reindex(x.k.unique()).fillna(0).std()*days**.5:+.1f}")
