"""Where will the mid be 1, 2, 5 and 10 s from now? Exchange moves by age, book imbalance, recent trades, the model's own price."""
import sys, time, pickle; sys.path[:0]=["/tmp/gm","/home/user/audit/work","/tmp"]
import numpy as np, taker_tape as tt, fair01
from pxlib import load_px
from grd import grids, spot
E=[0,50,100,200,400,800,1600,3200,6400]; FL=[0,100,300,1000,3000,10000]; H=[400,1000,2000,5000,10000]
def feats(W,s,PX,dt):
    o=grids(W,s,PX,dt)
    if o is None: return None
    tg,q,sl,S,f,g=o; F=[]; recv,ts,kd,px,sz=W[s]
    for r,p,j in S:
        v=np.stack([spot(r,p,tg-e) for e in E],1); F.append((v[:,:-1]-v[:,1:])*sl[:,None])
    k=(kd==2)|(kd==3); r=recv[k]; sg=np.where(kd[k]==2,1.,-1.)*sz[k]/100; cs=np.r_[0,np.cumsum(sg)]; c=lambda t: cs[np.searchsorted(r,t,side="right")]
    fl=np.stack([np.sign(x)*np.sqrt(np.abs(x)) for x in (c(tg-FL[i])-c(tg-FL[i+1]) for i in range(len(FL)-1))],1)*1e-3
    m=q[:,0]; pm=f[1][g]; m_=lambda t:np.interp(tg-t,tg,np.nan_to_num(m,nan=.5)); old=np.stack([m-m_(300),m_(300)-m_(1000),m_(1000)-m_(3000)],1)
    X=np.column_stack(F+[np.nan_to_num(q[:,1])*.01,fl,old,np.nan_to_num(pm-m)]); return tg,q,X,pm,f[2][g]
if __name__=="__main__":
    a=int(sys.argv[1]); t0=time.time(); dt=50; W=tt.load(a,4); src,recv,tp,pp,off=load_px(); PX={k:(recv[src==k],pp[src==k]) for k in (1,2)}; Z=None
    for s in list(W)[::2]:
        o=feats(W,s,PX,dt)
        if o is None: continue
        tg,q,X,pm,z=o; m=q[:,0]; up=float(fair01.O5.final[s]>=fair01.O5.k[s]); ok=(q[:,2]<=.031)&(q[:,3]<=1000)&(m>.05)&(m<.95)&np.isfinite(X).all(1)&(tg<(s+288)*1000)
        Y=np.stack([np.r_[m[h//dt:],np.full(h//dt,np.nan)]-m for h in H]+[up-m],1); ok&=np.isfinite(Y).all(1); X=X[ok]; Y=Y[ok]; r=(X.T@X,X.T@Y,(Y**2).sum(0),len(X)); Z=r if Z is None else tuple(u+v for u,v in zip(Z,r))
    pickle.dump(Z,open(f"/tmp/gm/g2_{a}.pkl","wb")); print(a,Z[3],round(time.time()-t0,1),"s",flush=True)
