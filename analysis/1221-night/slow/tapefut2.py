"""tapefut.py done fairly: the future's price in our file is the last one of a second, so the coin's price is taken from the same second (both 0 to 1 s old + 1), and the coin's direction is taken out with the FUTURES' price of the
moment after the look, otherwise the move the futures announce counts as luck.  BETA 0 = the coin's price alone.  tapefut2.py FILE"""
import sys, numpy as np, pandas as pd, tapefut as q, tape, tapeseq, tapeadj, gzip, json, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
from tape import kind, deltas
M,L=q.M,q.L; SP={}
B=json.load(gzip.open("/home/user/audit/d/hist2/bin1s-now.json.gz","rt"))
for c in L: s0,F,m,d=L[c]; SP[c]=np.log(F)-d
P={}
for k,A in M.items():
    c=kind(k)[0]
    if c not in L: continue
    s0,F,m,d=L[c]; n=len(F); j=np.floor(A[:,0]).astype(int)-s0; ok=(j>=1)&(j<n); j=np.clip(j,1,n-1); i=j-1; s1=SP[c][i]-np.log(A[:,1]); ld=np.log(F[i])-SP[c][i]-m[i]; h=np.exp(np.log(F[j])-m[j]); ok&=np.isfinite(ld)&np.isfinite(h)&np.isfinite(s1); P[k]=(ok,s1,ld,h)
def go(a):
    lam,m,x,late,be,fresh,short=a; N={}
    for k,(ok,s1,ld,h) in P.items():
        if (kind(k)[1] in("5m","15m"))!=short or ok.sum()<20: continue
        A=M[k][ok].copy(); dl=deltas(A[:,0],A[:,1],A[:,2],k); A[:,2]=np.clip(A[:,2]+dl*((0. if fresh else s1[ok])+be*ld[ok]),.001,.999); A[:,1]=h[ok]; N[k]=A
    if lam: N=tapeadj.adjust(N,lam)
    return a,tapeseq.sim(N,m,x,20.,late,gap=60. if short else 300.)
if __name__=="__main__":
    V=((0.,1),(0.,0),(.5,0),(1.,0)); NM=("coin's live price","coin 1 s old","+ half the futures' lead","+ all of it")
    for short in (False,True):
        R=(("v17: 4c",0.,.04,-.01),("2c, our price",0.,.02,0.),("v19",.5,.03,-.01),("v22",.5,.02,-.01),("v25",1.,.02,0.)) if not short else (("v18: 4c",0.,.04,-.01),("v18c/v20: 4c",1.,.04,-.01))
        J=[(lam,m,x,l,be,fr,short) for _,lam,m,x in R for l in (0,1) for be,fr in V]
        with ProcessPoolExecutor(4) as ex: Z=dict(ex.map(go,J))
        print("== 5 and 15 minutes" if short else "== slower markets")
        for nm,lam,m,x in R:
            for l in (0,1): print(f"  {nm:14s}{'5 s later' if l else 'at once  '} | "+" | ".join(f"{n}: {q.f(Z[lam,m,x,l,be,fr,short])}" for n,(be,fr) in zip(NM,V)),flush=True)
