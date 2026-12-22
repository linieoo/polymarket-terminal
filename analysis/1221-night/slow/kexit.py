"""Hourly strikes with Kalshi's second opinion: which signal, and when to sell"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist, vexit, warnings; warnings.filterwarnings("ignore")
from oos import CUT; import kfast; from vsize import buys
R={}
for lag,i in ((1,1),(3,3)):
    for c in ("btc","eth"):
        P=pd.read_pickle(f"kf-{c}.pkl"); G=hist.Fix(c,CUT[c]); A=pd.read_pickle(f"hs-{c}.pkl")[i]; A=A[A["T"].isin(P)].copy(); A["fk"],A["a"],A["b"],A["n"]=kfast.fk(A,P,G,lag); A.loc[(A.n<3)|~np.isfinite(A.fk),"fk"]=np.nan; R[lag,c]=A
def one(A,sig,m,ex):
    A=A.copy(); fe=.01*A.q*(1-A.q); o=A.f-A.q-fe; k=A.fk-A.q-fe; have=A.fk.notna(); A["edge"]={"ours":o.where(have,-1),"Kalshi":k.fillna(-1),"both":np.minimum(o,k).fillna(-1),"average":((o+k)/2).fillna(-1),"both, 3c and avg 5c":((o+k)/2).where((o>=.03)&(k>=.03),-1).fillna(-1)}[sig]
    P=buys(A,gap=300,nmax=5,l0=4,l1=110,q0=.2,q1=.93,m=m); f0=A.f.copy(); kk=A.fk.fillna(A.f); A["f"]={"ours":A.f,"average":(A.f+kk)/2,"higher":np.maximum(A.f,kk),"Kalshi":kk,"held":A.f}[ex]; r=vexit.sell(A,P,0. if ex!="held" else 9,nxt=2 if ex!="held" else 0,minl=1.); r["$"]=(P["size"]*P.q).clip(upper=20).values; return r
for lag in (1,3):
    for sig,m in (("ours",.03),("ours",.04),("both",.02),("both",.03),("both",.04),("average",.04),("both, 3c and avg 5c",.05),("Kalshi",.04)):
        o=[]
        for ex in ("held","ours","average","higher"):
            r=pd.concat([one(R[lag,c],sig,m,ex) for c in ("btc","eth")]); y=(r.pnl/r.q).values; x=(r.h/r.q).values; b=np.linalg.lstsq(np.c_[np.ones(len(x)),x],y,rcond=None)[0][1]; fr=y-b*x; o.append(f"{ex}: {kfast.tst(fr,r['T'])}% sd {100*y.std():.0f}% ${(r['$']*fr).sum()/10:+.0f}/day")
        print(f"{lag} s old, {sig} {100*m:.0f}c: "+" | ".join(o),flush=True)
