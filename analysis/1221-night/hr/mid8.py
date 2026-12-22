"""Is the hourly edge a time-stamp trick? Decide with a Bitcoin price several seconds older than the trade, and hedge from that older price too."""
import sys; sys.path[:0]=["/home/user/audit/hr","/home/user/audit/slow","/home/user/audit/scripts"]; import numpy as np, pandas as pd, slowall, mid4, warnings; warnings.filterwarnings("ignore"); from mid6 import one, ln
A=pd.read_pickle("M4.pkl").reset_index(drop=True); T=A[(A.kind=="1h")&(A.coin=="btc")].reset_index(drop=True); Q=mid4.lead("btc"); X=slowall.Spot("btc"); F=Q.F; W=60; u=np.sort(T.start.unique()); wi=np.searchsorted(u,T.start.values); cs=np.r_[0,np.cumsum(X.x)]; j=(u-X.s0).astype(int); lk=np.log((cs[j]-cs[j-60])/60)
up=lambda s,l,vv,k:(lambda z:np.where(z>=0,Q.chance(np.abs(z),W,l),1-Q.chance(np.abs(z),W,l)))((s-k)/vv)
m=np.arange(W); tm=u[:,None]+60.*m[None,:]; ls=np.log(X(tm.ravel()-1)); im=np.minimum(F.idx(tm.ravel()+1e-3),len(Q.L)-1); left=np.tile((W-m).astype(float),len(u)); v=np.sqrt(Q.var(im,np.maximum(left-.67,1/3))); e=2e-4; K=np.repeat(lk,W); d=((up(ls+e,left,v,K)-up(ls-e,left,v,K))/(2*e)).reshape(tm.shape); N=np.c_[ls.reshape(tm.shape),np.log(X(u+3569.))[:,None]]; G=np.c_[np.cumsum((d*np.diff(N,axis=1))[:,::-1],axis=1)[:,::-1],np.zeros(len(u))]
t=T.ts.values.astype(float); base=T.copy(); nex=1797264000 if False else 1797260400   # 14 Dec 15:00 UTC
def hedge_from(t0):
    S=np.log(X(t0)); ii=np.minimum(F.idx(t0),len(Q.L)-1); h=np.maximum((T.end.values-40.-t0)/60,1/3); vv=np.sqrt(Q.var(ii,h)); l0=(T.end.values-t0)/60; k=np.clip(np.ceil((t0-T.start.values)/60).astype(int),0,W); d0=(up(S+e,l0,vv,lk[wi])-up(S-e,l0,vv,lk[wi]))/(2*e); hg=d0*(N[wi,k]-S)+G[wi,k]; return T.ret-np.where(T.buyup,hg,-hg)
H1=hedge_from(t-1)
for lag in (1,2,3,5,10,20):
    t0=np.maximum(t-lag,T.start.values+1.); S=np.log(X(t0)); ii=np.minimum(F.idx(t0),len(Q.L)-1); h=np.maximum((T.end.values-40.-t0)/60,1/3); vv=np.sqrt(Q.var(ii,h)); l0=(T.end.values-t0)/60; z=(S-lk[wi])/vv; p=up(S,l0,vv,lk[wi]); k=np.clip(np.ceil((t0-T.start.values)/60).astype(int),0,W); d0=(up(S+e,l0,vv,lk[wi])-up(S-e,l0,vv,lk[wi]))/(2*e); hg=d0*(N[wi,k]-S)+G[wi,k]
    B=base.copy(); B["pc"]=np.where(B.buyup,p,1-p); B["z"]=np.where(B.buyup,z,-z); B["edge"]=B.pc-B.q-.01*B.q*(1-B.q); B["hret"]=H1; B["m"]=B.left/60; print("Bitcoin price",lag,"s before the trade's time stamp")
    for mm in (.02,.03): ln(one(B,mm,7,50,.5,.98),f"  edge>={mm}, 7-50 min, one buy a window"); 
    x=B[(B.edge>=.02)&(B.edge<.1)&(B.q>=.5)&(B.q<=.98)&(B.m>=7)&(B.m<=50)]; w=x.hret/x.q; wt=x.usd; print(f"   all such trades: {len(x)}, direction-free {100*(w*wt).sum()/wt.sum():+.2f}% by dollars, {100*w.mean():+.2f}% by trade")
    if lag in (1,5,10): ln(one(B[B.ts>=nex],.02,7,50,.5,.98),"   since the new exchange (14 Dec), edge>=.02"); ln(one(B[B.ts<nex],.02,7,50,.5,.98),"   before it, edge>=.02")
