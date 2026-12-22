"""Adds to the compact tables: nn (trades in the market in the last 5 minutes), m5, m10, m30 (what the coin's own last seconds did to the price of the share bought, $), b (usual gap). seqmv.py COIN [LAG] -> seqtabmLAG-COIN.pkl. LAG: the newest price used is this many seconds old at the trade (price at second t is known at t+1, so 1 is the newest honest one)"""
import sys, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, slowall, adjb, warnings; warnings.filterwarnings("ignore")
slowall.START="2026-08-31"; c0=sys.argv[1]; LAG=int(sys.argv[2]) if len(sys.argv)>2 else 1; x=slowall.Spot(c0); out=[]
def busy(A,W=300,skip=0):
    m,_=pd.factorize(A.market.values); o=np.lexsort((A.ts.values,m)); ts=A.ts.values[o].astype(float); mm=m[o]; t0=ts.min(); key=mm*1e7+(ts-t0); a=np.maximum(np.searchsorted(key,key-W),np.searchsorted(mm,mm)); b=np.maximum(np.searchsorted(key,key-skip,side="left"),a); r=np.empty(len(A)); r[o]=b-a; return r
for kind,cc,A,kw in pickle.load(open(f"seqtabd-{c0}.pkl","rb")):
    A=A.copy(); A["nn"]=busy(A); A["b"]=np.nan_to_num(adjb.base(A,300.)); t=A.ts.values.astype(float); p=x(t-LAG); s=np.where(A.yes,1.,-1.)*A.dyes.values
    for w in (5,10,30): A[f"m{w}"]=s*np.log(p/x(t-LAG-w))*100
    A['d13']=s*np.log(x(t-LAG)/x(t-3))*100  # from the price 3 s old (in f) to the one LAG s old
    out.append((kind,cc,A,kw))
pickle.dump(out,open(f"seqtabm{LAG}-{c0}.pkl","wb"),protocol=5); print(c0,"ok")
