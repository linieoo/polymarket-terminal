"""Compact tables of all slower markets for the simulator: seqtab.pkl = [(kind, coin, table, limits)], our price 3 s old"""
import sys, os, pickle, numpy as np, pandas as pd, re
src=open("seqall.py").read(); sys.argv=["x","20","1","signal"]; head=src.split("o=[]\n")[0]; exec(head); out=[]
for kind,c,A,kw in L:
    if A is None or not len(A): continue
    A=A[(A.ts>=U("2026-09-17"))&(A.ts<U("2026-12-21"))]
    if not len(A): continue
    B=pd.DataFrame({"market":pd.factorize(A.market)[0].astype(np.int32),"ts":A.ts.values.astype(np.int64),"yes":A.yes.values.astype(bool),"q":A.q.values.astype(float),"size":A["size"].values.astype(float),"f":A.f.values.astype(float),"won":A.won.values.astype(float),"left":A.left.values.astype(float),"T":(A["T"] if "T" in A else A["end"]).values.astype(np.int64),"H":(A.ret-A.hret).values.astype(float) if "hret" in A else 0.}); B["coin"]=c; B["dyes"]=0.; out.append((kind,c,B.sort_values("ts",kind="stable").reset_index(drop=True),kw)); print(kind,c,len(B),B.market.nunique(),flush=True)
pickle.dump(out,open("seqtab.pkl","wb"),protocol=5)
