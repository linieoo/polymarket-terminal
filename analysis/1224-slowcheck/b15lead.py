import sys,glob; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from w15b import res,tst
fs=sorted(glob.glob("/tmp/b15b-*.pkl")); D=[pd.read_pickle(f) for f in fs]; lags=(0,1,2,3,5)
def pl(r):
    g=r.groupby("T").y; s=g.sum(); n=g.size(); m=r.y.mean(); return f"{100*m:+5.1f}% (+-{100*np.sqrt(((s-m*n)**2).sum())/len(r):.1f}, {len(r)})"
for (q0,q1,nm) in ((.5,.95,"leader"),(.2,.5,"behind")):
    for i,ag in enumerate(lags):
        if ag not in (1,2,5): continue
        R=pd.concat([res(d[i],.04,q0=q0,q1=q1,gap=30,nmax=5,l0=1.5,l1=14) for d in D]); H=pd.concat([res(d[i],.04,q0=q0,q1=q1,gap=30,nmax=5,l0=1.5,l1=14,sell=False) for d in D]); n=R["T"]>=1797206400; k=H["T"]>=1797206400
        print(f"BTC 15m {nm}, 4c, price {ag} s old: sold plain {pl(R)}, free {tst(R.f,R['T'])} | held plain {pl(H)} | since NEX sold {pl(R[n])} held {pl(H[k])}",flush=True)
