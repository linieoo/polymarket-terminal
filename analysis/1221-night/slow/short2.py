"""Short windows: does it help not to buy right after the coin moved against us, or only in quiet windows? Plain $ a day of the calm rule with the usual gap out.  short2.py COIN 5|15"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, hist, fix15, adjb, noonseq as s, warnings; warnings.filterwarnings("ignore")
c=sys.argv[1]; mi=int(sys.argv[2]); STEP=mi*60; G=fix15.Fix15(c,cut="2026-11-27",step=STEP,lefts=[1.5,2,3,4,4.9]) if STEP==300 else fix15.Fix15(c); X=G.X
L=pd.read_pickle(f"w5-{c}.pkl") if mi==5 else pd.read_pickle(f"w15b-{c}.pkl"); Ls={1:L[1],3:L[2]} if mi==5 else {1:L[0],3:L[1]}
Av=lambda t:np.mean([X(t-j) for j in range(1,61)],axis=0)
B=dict(gap_buy=60.,q0=.15,q1=.95,y_take=-.01,side_cap=1.,nbuy=10,cap=1e9,day_cap=1e9,m_bid=1,y_lim=1.,sell_until=.5,lo=1. if mi==5 else 1.5,hi=5. if mi==5 else 13.,coins=(c,),perday=86400/STEP)
def busy(A,W):
    m,_=pd.factorize(A.market.values); o=np.lexsort((A.ts.values,m)); ts=A.ts.values[o].astype(float); mm=m[o]; t0=ts.min(); key=mm*1e7+(ts-t0); a=np.maximum(np.searchsorted(key,key-W),np.searchsorted(mm,mm)); b=np.maximum(np.searchsorted(key,key,side="left"),a); r=np.empty(len(A)); r[o]=b-a; return r
for age,A in Ls.items():
    A=A.sort_values("ts",kind="stable").reset_index(drop=True); A["coin"]=c; A["dyes"]=0.; A["H"]=0.; A["yes"]=A.yes.astype(bool); A["T"]=A["T"].astype(int); mk=np.unique(A.market); lo=pd.Series(Av(mk),index=mk).reindex(A.market).values; t=A.ts.values.astype(float)-age; T=A.market.values+STEP-40.; up=lambda x:G.up(np.minimum(t,T-10),T,lo,x); p0=up(X(t.astype(int))); sg=np.where(A.yes,1.,-1.); mv={w:sg*(p0-up(X((t-w).astype(int)))) for w in (3,5,10)}; f=A.f.values; z=np.nan_to_num(adjb.base(A,60)); fb=f-z; n60=busy(A,60)
    for late in ((0.,2.) if age==1 else (0.,)):
        nm=f"{c} {mi}m {age} s"+(" late" if late else ""); show=lambda lab,blk,m=.04: print(f"{nm:18s} {lab:30s} | {adjb.line(A,fb,late,B,block=blk,m_buy=m)}",flush=True)
        show("base 4c",None)
        for w in (3,5,10): show(f"coin not 1c against us in {w} s",mv[w]<=-.01)
        show("coin with us by 1c in 5 s",mv[5]<.01); show("coin with us by 3c in 5 s",mv[5]<.03)
        q=np.median(n60[(fb-A.q.values>=.045)]); show(f"quiet (< {q:.0f} trades a minute)",(n60>=q)|(mv[5]<=-.01)); show(f"busy (>= {q:.0f})",(n60<q)|(mv[5]<=-.01)); show("6c, not against us in 5 s",mv[5]<=-.01,.06)
