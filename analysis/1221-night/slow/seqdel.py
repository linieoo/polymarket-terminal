"""Adds the slope to the compact tables: what a Yes share gains when the coin rises 1 % (dyes), from our volatility forecast; 0 for the noon markets (some pay between two strikes). seqdel.py COIN -> seqtabd-COIN.pkl"""
import sys, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist, warnings; warnings.filterwarnings("ignore")
from oos import CUT; from scipy.stats import norm
c0=sys.argv[1]; G=hist.Fix(c0,CUT.get(c0)); out=[]
for n,(kind,c,A,kw) in enumerate(pickle.load(open("seqtab.pkl","rb"))):
    if c!=c0 and not (c=="b3" and c0=="btc"): continue
    A=A.copy(); t=A.ts.values.astype(float); T=A["T"].values-(40. if "windows" in kind else 0.); i=np.minimum(G.F.idx(t),len(G.Q.L)-1); h=np.maximum((T-t)/60,1.); sd=np.sqrt(G.Q.var(i,h)); fy=np.where(A.yes,A.f,1-A.f); d=norm.pdf(norm.ppf(np.clip(fy,.002,.998)))/sd*.01; A["dyes"]=0. if kind=="noon" else d; A["market"]=A.market+n*100000; out.append((kind,c,A,kw)); print(kind,c,len(A),"median slope $ per share and 1 %",round(float(np.median(A.dyes)),2),flush=True)
pickle.dump(out,open(f"seqtabd-{c0}.pkl","wb"),protocol=5)
