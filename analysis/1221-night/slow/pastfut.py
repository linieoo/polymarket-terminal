"""The calm rule on takers' trades with the futures' lead in our price: our price moved by SHARE of ln(future/coin) less its mean of 5 minutes, both one second old.  Slower markets since 18 November.
pastfut.py makes seqtabf-COIN.pkl from seqtabm1-COIN.pkl (columns d13 += SHARE * the lead's worth) for calm2.py-like runs, then runs the rules"""
import sys, glob, os, json, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, slowall, calm2, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
D0,D1="2026-11-18","2026-12-20"
def lead(c,base=300):
    slowall.START="2026-11-10"; X=slowall.Spot(c); fs=[f"/home/user/audit/d/futs/{c.upper()}USDT-{d:%Y%m%d}.npy" for d in pd.date_range(D0,D1)]; fs=[f for f in fs if os.path.exists(f)]; t0=pd.Timestamp(D0).timestamp(); F=np.full(86400*33,np.nan)
    for f in fs: i=int(pd.Timestamp(f[-12:-4]).timestamp()-t0); F[i:i+86400]=np.load(f)
    F=pd.Series(F).ffill(limit=30).values; t=t0+np.arange(len(F)); k=t<X.end-5; d=np.full(len(F),np.nan); d[k]=np.log(F[k]/X(t[k])); m=pd.Series(d).rolling(base,min_periods=200).mean().values; return t0,(d-m)*100,len(fs)
def make(c):
    t0,L,n=lead(c); out=[]; info=[]
    for kind,cc,A,kw in pickle.load(open(f"seqtabm1-{c}.pkl","rb")):
        A=A[(A.ts>=t0+600)&(A.ts<t0+len(L))].copy()
        if len(A)<200: continue
        i=(A.ts.values.astype(int)-1-int(t0)); x=L[np.clip(i,0,len(L)-1)]; ok=np.isfinite(x); A=A[ok]; x=x[ok]; s=np.where(A.yes,1.,-1.)*A.dyes.values; A["lead"]=s*x; f=A.f.values+A.d13.values; y=A.won.values; g=np.clip(f,.005,.995); h=np.clip(f+A.lead.values,.005,.995); ll=lambda p:-(y*np.log(p)+(1-y)*np.log(1-p)); z=pd.Series(ll(g)-ll(h)).groupby(A.market.values).mean(); gap=A.q.values-f; info.append(f"{c} {kind:15s} {len(A):6d} trades, lead's worth sd {100*A.lead.std():.2f}c, price better by {z.mean():+.5f} (t {z.mean()/z.std()*len(z)**.5:+.1f}), takers' price has {np.dot(A.lead,gap)/np.dot(A.lead,A.lead):.2f} of it"); out.append((kind,cc,A,kw))
    pickle.dump(out,open(f"seqtabmf-{c}.pkl","wb"),protocol=5); return n,info
if __name__=="__main__":
    with ProcessPoolExecutor(4) as ex:
        for n,i in ex.map(make,sys.argv[1:] or ("btc","eth","sol","xrp")): print(n,"days"); print("\n".join(i),flush=True)
