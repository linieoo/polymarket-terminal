"""Do the futures warn us of false bargains?  Every live offer of the night (5 s tape), our fair price moved by BETA of the futures' lead (ln(future/coin) less its mean of 5 minutes) before the rule looks at it.
tapefut.py fut1s-*.json.gz"""
import sys, gzip, json, numpy as np, pandas as pd, tape, tapeseq, tapeadj, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
from tape import kind, deltas, end_of
SY={"btc":"BTCUSDT","eth":"ETHUSDT","sol":"SOLUSDT","xrp":"XRPUSDT"}
def series(fn):
    FU=json.load(gzip.open(fn,"rt")); B=json.load(gzip.open("/home/user/audit/d/hist2/bin1s-now.json.gz","rt")); L={}
    for c,rows in FU.items():
        b=B[SY[c]]; s0=b["from"]; s0=int(s0//1000 if s0>1e12 else s0); S=pd.Series([np.nan if v is None else float(v) for v in b["close"]]).ffill().values; r=np.array(rows,float); F=np.full(len(S),np.nan); i=(r[:,0]-s0).astype(int); k=(i>=0)&(i<len(S)); F[i[k]]=r[k,1]; F=pd.Series(F).ffill(limit=5).values; d=np.log(F/S); m=pd.Series(d).rolling(300,min_periods=60).mean().values; L[c]=(s0,F,m,d)
    return L
def leads(M,L):
    """per market: the lead at each look: the future's last price of the second before against the live price of the look"""
    D={}
    for k,A in M.items():
        c=kind(k)[0]
        if c not in L: continue
        s0,F,m,d=L[c]; i=np.floor(A[:,0]).astype(int)-1-s0; ok=(i>=0)&(i<len(F)); i=np.clip(i,0,len(F)-1); x=np.where(ok,np.log(F[i]/A[:,1])-m[i],np.nan); D[k]=x
    return D
def go(a):
    lam,m,x,late,be,short=a; N={}
    for k,A in M.items():
        if k not in D or (kind(k)[1] in("5m","15m"))!=short: continue
        ok=np.isfinite(D[k]); 
        if ok.sum()<20: continue
        A=A[ok].copy(); A[:,2]=np.clip(A[:,2]+deltas(A[:,0],A[:,1],A[:,2],k)*be*D[k][ok],.001,.999); N[k]=A
    if lam: N=tapeadj.adjust(N,lam)
    return a,tapeseq.sim(N,m,x,20.,late,gap=60. if short else 300.)
def f(P):
    if not len(P): return "-"
    g=P.groupby("T").free.sum(); q=P.groupby("T").put.sum(); r=P.free.sum()/P.put.sum(); return f"{P.buys.sum():4d} buys ${P.put.sum():5.0f} plain {P.raw.sum():+6.0f}, no direction {P.free.sum():+6.1f} = {100*r:+5.1f}% ± {100*np.sqrt(((g-r*q)**2).sum())/P.put.sum():.1f}"
if __name__=="__main__":
    pass
tape.vols(); M=tape.load(); L=series(sys.argv[1]); D=leads(M,L)
if __name__=="__main__":
    print({c:f"lead sd {1e4*np.nanstd(v[3]-v[2]):.2f} bp, {np.isfinite(v[2]).sum()} s" for c,v in L.items()})
    # who follows whom tonight
    for c,(s0,F,m,d) in L.items():
        S=np.log(F)-d; x=d-m; o=[]
        for h in (1,2,5,15): y=S[h:]-S[:-h]; z=x[:-h]; k=np.isfinite(y)&np.isfinite(z); o.append(f"{h} s {np.dot(z[k],y[k])/np.dot(z[k],z[k]):.2f}")
        print(c,"the coin follows this part of the futures' lead within",", ".join(o))
    for short in (False,True):
        R=(("v17: 4c",0.,.04,-.01),("2c, our price",0.,.02,0.),("v19",.5,.03,-.01),("v22",.5,.02,-.01),("v25",1.,.02,0.)) if not short else (("v18: 4c",0.,.04,-.01),("v18c/v20: 4c",1.,.04,-.01))
        J=[(lam,m,x,l,be,short) for _,lam,m,x in R for l in (0,1) for be in (0.,.7,1.)]
        with ProcessPoolExecutor(4) as ex: Z=dict(ex.map(go,J))
        print("== 5 and 15 minutes" if short else "== slower markets")
        for nm,lam,m,x in R:
            for l in (0,1): print(f"  {nm:14s}{'5 s later' if l else 'at once  '} | "+" | ".join(f"futures x{be:g}: {f(Z[lam,m,x,l,be,short])}" for be in (0.,.7,1.)),flush=True)
