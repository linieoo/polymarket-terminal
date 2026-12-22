"""How much of a Binance/Coinbase move is still missing in the Polymarket mid we see, by age of the move (our receive times)."""
import sys, time, pickle; sys.path[:0]=["/home/user/audit/work","/tmp"]
import numpy as np, taker_tape as tt, fair01, numba as nb
from pxlib import load_px
from mkimb import seen
def grids(W,s,PX,dt=20,a=5,b=296):
    recv,ts,kd,px,sz=W[s]; tg=np.arange((s+a)*1000,(s+b)*1000,dt,dtype=np.int64); q=seen(recv.astype(np.int64),kd.astype(np.int64),px.astype(np.int64),sz.astype(np.int64),tg,5)
    o=fair01.fair(s,s+1,s+299)
    if o is None: return None
    g=np.clip((tg-o[0][0])//100,0,len(o[0])-1); sd=o[3][g]; left=s+300-tg/1000; op=np.clip(left/60,0,1); m=np.clip(q[:,0],.02,.98); y=np.log(m/(1-m))/1.7; slope=np.exp(-y*y/2)/2.5066/sd*op
    S=[]
    for k in (2,1):
        r,p=PX[k]; j=np.searchsorted(r,tg,side="right")-1; S.append((r,p,j))
    return tg,q,slope,S,o,g
def spot(r,p,t): return p[np.maximum(np.searchsorted(r,t,side="right")-1,0)]
E=[0,20,40,60,80,100,150,200,300,500,1000,2000]; H=[40,100,200,400,1000]
if __name__=="__main__":
    a=int(sys.argv[1]); t0=time.time(); W=tt.load(a,4); src,recv,tp,pp,off=load_px(); PX={k:(recv[src==k],pp[src==k]) for k in (1,2)}
    n=2*(len(E)-1)+1; XX=np.zeros((n,n)); XY=np.zeros((n,len(H))); YY=np.zeros(len(H)); N=0
    for s in list(W)[::2]:
        o=grids(W,s,PX)
        if o is None: continue
        tg,q,sl,S,_,_=o; F=[]
        for r,p,j in S:
            v=np.stack([spot(r,p,tg-e) for e in E],1); F.append((v[:,:-1]-v[:,1:])*sl[:,None])
        X=np.column_stack(F+[np.nan_to_num(q[:,1])*.01]); m=q[:,0]; ok=(q[:,2]<=.031)&(q[:,3]<=1000)&(m>.05)&(m<.95)&np.isfinite(X).all(1)&(tg<(s+290)*1000)
        Y=np.stack([np.r_[m[h//20:],np.full(h//20,np.nan)]-m for h in H],1); ok&=np.isfinite(Y).all(1)&(np.abs(Y)<.3).all(1); X=X[ok]; Y=Y[ok]; XX+=X.T@X; XY+=X.T@Y; YY+=(Y**2).sum(0); N+=len(X)
    pickle.dump((XX,XY,YY,N),open(f"/tmp/gm/grd_{a}.pkl","wb")); print(a,len(W),N,round(time.time()-t0,1),"s",flush=True)
