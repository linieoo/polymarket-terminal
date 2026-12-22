"""Guarded maker on the tapes: quotes at the edge of the book, pulled as soon as Binance/Coinbase moves say the book is about to move. Exact queue, 100 ms taker hold, our 45 ms way."""
import sys, time, pickle; sys.path[:0]=["/tmp/gm","/home/user/audit/work","/tmp"]
import numpy as np, pandas as pd, taker_tape as tt, fair01, esim2
from pxlib import load_px
from grd import grids, spot, E, H
beta=np.load("/tmp/gm/beta.npy") if __import__("os").path.exists("/tmp/gm/beta.npy") else None
O5=fair01.O5
def prep(W,PX,dt=20):
    P={}
    for s in W:
        o=grids(W,s,PX,dt)
        if o is None: continue
        tg,q,sl,S,f,g=o; F=[]
        for r,p,j in S:
            v=np.stack([spot(r,p,tg-e) for e in E],1); F.append((v[:,:-1]-v[:,1:])*sl[:,None])
        X=np.column_stack(F+[np.nan_to_num(q[:,1])*.01]); P[s]=(tg,q,X,f[1][g],f[2][g])
    return P
def fair(P,s,hz=3,imb=1.,spw=1.,a=10,b=290,mlo=.05,mhi=.95,maxsp=.031,maxage=1000,clip=.05):
    tg,q,X,pm,z=P[s]; bt=beta[:,hz].copy(); bt[:-1]*=spw; bt[-1]*=imb; m=q[:,0]; d=np.clip(X@bt,-clip,clip); left=s+300-tg/1000
    return tg,np.where((left>=a)&(left<=b)&(q[:,2]<=maxsp)&(q[:,3]<=maxage)&(m>mlo)&(m<mhi)&np.isfinite(d),m+d,np.nan)
def run(W,P,lat_new=45,lat_can=45,h=.004,hc=.001,nlev=1,step=1,size=50.,max_inv=200.,skew=0.,qm=1,lo=30,hi=970,one=0,xd=None,maxf=20000,**kw):
    rows=[]; wins=[]
    for s in P:
        recv,ts,kd,px,sz=W[s]; tg,f=fair(P,s,**kw); q=P[s][1]
        out,inv,sent,rej=esim2.maker(recv.astype(np.int64),np.maximum.accumulate(ts).astype(np.int64),kd.astype(np.int64),px.astype(np.int64),sz.astype(np.int64),tg,f,0,len(tg),lat_new,lat_can,h,hc,nlev,step,size*100,max_inv*100,skew/100,qm,lo,hi,maxf,one,(150 if s<1797606000 else 100) if xd is None else xd,np.zeros(len(tg),np.int64))
        up=float(O5.final[s]>=O5.k[s]); wins.append((s,len(out),sent,rej))
        if len(out):
            sh=out[:,3]/100; p=out[:,2]/1000; sg=np.where(out[:,1]==0,1,-1); M=q[:,0]; mo=[]
            for d in (300,2000,10000,60000):
                j=((out[:,0]+d-tg[0])//(tg[1]-tg[0])).astype(int); v=np.where(j<len(tg),M[np.clip(j,0,len(tg)-1)],up); v=np.where(np.isnan(v),up,v); mo.append(sg*(v-p))
            rows.append(np.column_stack([np.full(len(out),s),out[:,0],out[:,1],p,sh,out[:,5],sg*(up-p)]+mo))
    R=pd.DataFrame(np.concatenate(rows) if rows else np.zeros((0,11)),columns=["start","ts","side","p","sh","cause","fin","m300","m2","m10","m60"]); return R,pd.DataFrame(wins,columns=["start","fills","sent","rej"])
def summ(R,V,nm):
    if len(R)<5: print(nm,len(R),"fills"); return
    c=lambda k:100*(R[k]*R.sh).sum()/R.sh.sum(); reb=(.05*R.p*(1-R.p)*.2*R.sh).sum(); w=((R.m10*R.sh).groupby(R.start).sum()).reindex(V.start).fillna(0); wf=((R.fin*R.sh).groupby(R.start).sum()).reindex(V.start).fillna(0); t=lambda w:w.mean()/w.std()*len(w)**.5
    print(f"{nm:44s} {len(V)}w fills {len(R):6d} sh/w {R.sh.sum()/len(V):6.0f} | c/share after .3 s {c('m300'):+.2f} 2 s {c('m2'):+.2f} 10 s {c('m10'):+.2f} (t {t(w):+.1f}) 60 s {c('m60'):+.2f} final {c('fin'):+.2f} (t {t(wf):+.1f}) | rebate +{100*reb/R.sh.sum():.2f} | per day final+rebate ${(wf.sum()+reb)/len(V)*288:+.0f} | orders/w {V.sent.mean():.0f} rejected {100*V.rej.sum()/V.sent.sum():.0f}%",flush=True)
if __name__=="__main__":
    a=int(sys.argv[1]); t0=time.time(); W=tt.load(a,4); W={s:W[s] for s in list(W)[1::2]}; src,recv,tp,pp,off=load_px(); PX={k:(recv[src==k],pp[src==k]) for k in (1,2)}; P=prep(W,PX); out={}
    for nm,kw in {"no guard (mid only)":dict(imb=0,spw=0),"imbalance only":dict(imb=1,spw=0),"spot only":dict(imb=0,spw=1),"spot + imbalance":dict()}.items():
        for h,hc in ((.004,.001),(.006,.003),(.010,.005)): out[f"{nm} h {h} keep {hc}"]=run(W,P,h=h,hc=hc,**kw)
    for lat in (5,150): out[f"spot + imbalance h .006 keep .003 way {lat} ms"]=run(W,P,lat_new=lat,lat_can=lat,h=.006,hc=.003)
    pickle.dump(out,open(f"/tmp/gm/gmk_{a}.pkl","wb")); print(a,len(P),round(time.time()-t0,1),"s",flush=True)
