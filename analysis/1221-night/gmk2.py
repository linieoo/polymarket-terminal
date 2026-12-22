"""Maker quoting around the price predicted a few seconds ahead (exchange moves, imbalance, flow, model)."""
import sys, time, pickle; sys.path[:0]=["/tmp/gm","/home/user/audit/work","/tmp"]
import numpy as np, pandas as pd, taker_tape as tt, fair01, gmk
from pxlib import load_px
from grd2 import feats, H
B2=np.load("/tmp/gm/beta2.npy"); gmk.beta=B2
def prep(W,PX,dt=50):
    P={}
    for s in W:
        o=feats(W,s,PX,dt)
        if o is not None: P[s]=o
    return P
def fair(P,s,hz=3,imb=1.,spw=1.,a=10,b=290,mlo=.08,mhi=.92,maxsp=.031,maxage=1000,clip=.08):
    tg,q,X,pm,z=P[s]; m=q[:,0]; d=np.clip(X@B2[:,hz],-clip,clip); left=s+300-tg/1000
    return tg,np.where((left>=a)&(left<=b)&(q[:,2]<=maxsp)&(q[:,3]<=maxage)&(m>mlo)&(m<mhi)&np.isfinite(d),m+d,np.nan)
gmk.fair=fair
if __name__=="__main__":
    a=int(sys.argv[1]); t0=time.time(); W=tt.load(a,4); W={s:W[s] for s in list(W)[1::2]}; src,recv,tp,pp,off=load_px(); PX={k:(recv[src==k],pp[src==k]) for k in (1,2)}; P=prep(W,PX); out={}
    for hz in (1,3,4):
        for h,hc in ((.005,.002),(.01,.006),(.02,.014),(.03,.022)): out[f"horizon {H[hz]} ms, h {h} keep {hc}"]=gmk.run(W,P,h=h,hc=hc,hz=hz)
    for h,hc in ((.01,.006),(.02,.014)): out[f"horizon 5000 ms, h {h} keep {hc}, way 5 ms"]=gmk.run(W,P,h=h,hc=hc,hz=3,lat_new=5,lat_can=5)
    pickle.dump(out,open(f"/tmp/gm/gmk2_{a}.pkl","wb")); print(a,len(P),round(time.time()-t0,1),"s",flush=True)
