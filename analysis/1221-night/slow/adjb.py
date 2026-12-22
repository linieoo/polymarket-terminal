"""Old disagreement against fresh moves: our fair price less our usual gap to this market's trades of the last W seconds (LAM of it). Does the calm rule earn more, plain profit?  adjb.py COIN 5|15 [W]"""
import sys; import numpy as np, pandas as pd, noonseq as s, warnings; warnings.filterwarnings("ignore")
T1=pd.Timestamp("2026-12-14 15:00").timestamp()
def base(A,W=60,skip=3,nmin=3):
    """mean of (our price - trade price) for Yes over the trades W..skip seconds before each trade, per market; A sorted by ts"""
    m,_=pd.factorize(A.market.values); o=np.lexsort((A.ts.values,m)); ts=A.ts.values[o]; mm=m[o]; t0=ts.min(); key=mm*1e7+(ts-t0); y=A.yes.values[o].astype(bool); g=np.where(y,A.f.values[o]-A.q.values[o],A.q.values[o]-A.f.values[o]); cs=np.r_[0,np.cumsum(g)]; a=np.searchsorted(key,key-W); a=np.maximum(a,np.searchsorted(mm,mm)); b=np.searchsorted(key,key-skip,side="right"); b=np.maximum(b,a); n=b-a; r=np.where(n>=nmin,(cs[b]-cs[a])/np.maximum(n,1),np.nan); out=np.empty(len(A)); out[o]=np.where(y,r,-r); return out
def line(A,fb,late,B,block=None,**k):
    o=[]
    for new in (0,1):
        z=((A.ts>=T1) if new else (A.ts<T1)).values
        if z.sum()<2000: o.append(f"{'-':62s}"); continue
        Y=A[z].reset_index(drop=True); Y["f"]=fb[z]; R,n,usd,held=s.run(Y,late=late,block=None if block is None else block[z],**{**B,**k}); dd=Y.market.nunique()/B["perday"]; r=R.raw; g=r.groupby(R.index//86400).sum(); o.append(f"{n[0]/dd:4.0f} buys ${usd[0]/dd:5.0f} {r.sum()/dd:+7.1f}/day (t {r.mean()/r.std()*len(r)**.5:+.1f}) {100*r.sum()/max(usd[0],1):+5.1f}% up {(g>0).sum():2d}/{len(g):2d}")
    return " | ".join(o)
def go(name,Ls,coin,B,W=60):
    """Ls: {age: table}"""
    for age,A in Ls.items():
        A=A.sort_values("ts",kind="stable").reset_index(drop=True); A["coin"]=coin; A["dyes"]=0.; A["H"]=0.; A["yes"]=A.yes.astype(bool); A["T"]=A["T"].astype(int); b=base(A,W); f=A.f.values; z=np.nan_to_num(b)
        if age==min(Ls):
            fee=.01*A.q*(1-A.q); print(f"== {name}: usual gap, sd {100*np.nanstd(b):.1f}c; signals 4c+ by our price {int((f-A.q-fee>=.04).sum())}, still 4c+ after taking the usual gap away {int(((f-A.q-fee>=.04)&(f-z-A.q-fee>=.04)).sum())}")
        for late in (0.,2.) if age==min(Ls) else (0.,):
            nm=f"{name} {age} s"+(", 2 s late" if late else "")
            print(f"{nm:22s} our price 4c      | {line(A,f,late,B)}",flush=True)
            for lam,m in ((1.,.03),(1.,.04),(.6,.04)): print(f"{'':22s} less {lam:.1f} usual, {100*m:.0f}c | {line(A,f-lam*z,late,B,m_buy=m)}",flush=True)
            print(f"{'':22s} both 4c           | {line(A,f,late,B,block=(f-z-A.q.values-.01*A.q.values*(1-A.q.values)<.04))}",flush=True)
if __name__=="__main__":
    c=sys.argv[1]; m=int(sys.argv[2]); W=int(sys.argv[3]) if len(sys.argv)>3 else 60
    if m==5: L=pd.read_pickle(f"w5-{c}.pkl"); Ls={1:L[1],3:L[2]}
    else: L=pd.read_pickle(f"w15b-{c}.pkl"); Ls={1:L[0],3:L[1]}
    B=dict(gap_buy=60.,q0=.15,q1=.95,y_take=-.01,side_cap=1.,nbuy=10,cap=1e9,day_cap=1e9,m_bid=1,y_lim=1.,sell_until=.5,lo=1. if m==5 else 1.5,hi=5. if m==5 else 13.,coins=(c,),perday=86400/60/m)
    go(f"{c} {m}m",Ls,c,B,W)
