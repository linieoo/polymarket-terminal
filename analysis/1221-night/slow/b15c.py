import sys,glob; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from w15b import res,tst
fs=sorted(glob.glob("/tmp/b15b-*.pkl")); D=[pd.read_pickle(f) for f in fs]; lags=(0,1,2,3,5)
for m in (.04,):
    for (q0,q1,nm) in ((.5,.95,"favourites"),(.2,.5,"underdogs")):
        for i,ag in enumerate(lags):
            R=[res(d[i],m,q0=q0,q1=q1,gap=30,nmax=5,l0=.75,l1=5.5) for d in D]; H=[res(d[i],m,q0=q0,q1=q1,gap=30,nmax=5,l0=.75,l1=5.5,sell=False) for d in D]; r=pd.concat(R); h=pd.concat(H); g=[d[i] for d in D]; usd=sum((x.q*x["size"])[(x.edge>=m)&(x.q>=q0)&(x.q<=q1)&(x.left>=.75)].sum() for x in g)/44; print(f"{nm} {100*m:.0f}c+, price {ag} s old: sold at fair {tst(r.f,r['T'])}, raw {100*r.y.mean():+.1f}%, held {tst(h.f,h['T'])} | by period "+" ".join(f"{100*x.f.mean():+.0f}%" for x in R)+f" | ${usd:.0f} of takers a day, sold {100*r.sold.mean() if 'sold' in r else 0:.0f}%",flush=True)
