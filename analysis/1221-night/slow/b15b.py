"""Bitcoin 15-minute windows, last five minutes: how fast must one be? favourites and underdogs by price age.  b15b.py FROM TO"""
import sys,glob; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, hist, fix15, w15, warnings; warnings.filterwarnings("ignore")
a,b=sys.argv[1:3]; F=[f for f in sorted(glob.glob("/home/user/audit/d/takers/out/takers-15m-*.csv.zst")) if a<=f[-16:-8]<=b]; G15=fix15.Fix15("btc",cut="2026-11-25"); w15.hist.Fix=lambda *x,**k:G15; lags=(0,1,2,3,5); A5=w15.load("btc",files=F,lags=lags)
for A in A5: x=.04*A.q*(1-A.q); A["edge"]-=x; A["ret"]-=x; A["hret"]-=x
pd.to_pickle(A5,f"/tmp/b15b-{a}.pkl")
