"""Same trades with Bitcoin's (Ether's) direction taken out: a free minute-by-minute hedge on the model's delta. Unbiased whatever the model is worth, far less noise."""
import sys; sys.path[:0]=["/home/user/audit/hr","/home/user/audit/slow","/home/user/audit/scripts"]; import numpy as np, pandas as pd, slowall, warnings; warnings.filterwarnings("ignore")
import mid4
def hedge(A,coin,kind,Q):
    T=A[(A.coin==coin)&(A.kind==kind)].copy(); W=60 if kind=="1h" else 240; X=slowall.Spot(coin); F=Q.F; u=np.sort(T.start.unique()); wi=np.searchsorted(u,T.start.values); K=T.groupby("start").K.first().reindex(u).values
    # price to beat on the spot scale used for z (Kb), recovered from the trades: x = log(S/Kb) at the trade
    t=T.ts.values.astype(float); ii=np.minimum(F.idx(t),len(Q.L)-1); h=np.maximum((T.end.values-40.-t)/60,1/3); x=np.where(T.buyup,T.z,-T.z)*np.sqrt(Q.var(ii,h)); S=X(t-1); kb=pd.Series(np.log(S)-x).groupby(T.start.values).median().reindex(u).values
    m=np.arange(0,W); tm=u[:,None]+60.*m[None,:]; Sm=X(tm.ravel()-1).reshape(tm.shape); im=np.minimum(F.idx(tm.ravel()+1e-3),len(Q.L)-1); left=(W-m)[None,:].repeat(len(u),0).ravel().astype(float); v=np.sqrt(Q.var(im,np.maximum(left-.67,1/3))); lk=np.repeat(kb,W); up=lambda s,l,vv,k:(lambda z:np.where(z>=0,Q.chance(np.abs(z),W,l),1-Q.chance(np.abs(z),W,l)))((s-k)/vv)
    e=2e-4; ls=np.log(Sm.ravel()); d=((up(ls+e,left,v,lk)-up(ls-e,left,v,lk))/(2*e)).reshape(tm.shape); lsm=ls.reshape(tm.shape); nxt=np.c_[lsm[:,1:],np.log(X(u+W*60-31.))[:,None]]; G=np.c_[np.cumsum((d*(nxt-lsm))[:,::-1],axis=1)[:,::-1],np.zeros(len(u))]; N=np.c_[lsm,np.log(X(u+W*60-31.))[:,None]]
    j=np.clip(np.ceil((t-T.start.values)/60).astype(int),0,W); l0=T.left.values/60; vv=np.sqrt(Q.var(ii,h)); lS=np.log(S); d0=(up(lS+e,l0,vv,kb[wi])-up(lS-e,l0,vv,kb[wi]))/(2*e); hg=d0*(N[wi,j]-lS)+G[wi,j]; T["hret"]=T.ret-np.where(T.buyup,hg,-hg); return T
def row(v):
    s=v["size"]; b=v.groupby("wid").apply(lambda g:pd.Series({"r":(g.ret*g["size"]).sum(),"h":(g.hret*g["size"]).sum()}),include_groups=False); u=v.usd.sum(); return pd.Series({"trades":len(v),"win":len(b),"usd":round(u),"price":np.average(v.q,weights=s),"fair":np.average(v.pc,weights=s),"won":np.average(v.won,weights=s),"edge c":100*np.average(v.edge,weights=s),"ret %":100*(v.ret*s).sum()/u,"t":b.r.mean()/b.r.std()*len(b)**.5,"hedged c":100*np.average(v.hret,weights=s),"hedged %":100*(v.hret*s).sum()/u,"ht":b.h.mean()/b.h.std()*len(b)**.5})
if __name__=="__main__":
    A=pd.read_pickle("M4.pkl").reset_index(drop=True); out=[]
    for coin in ("btc","eth"):
        Q=mid4.lead(coin)
        for kind in ("1h","4h"): T=hedge(A,coin,kind,Q); print(coin,kind,"sd raw",T.ret.std().round(3),"hedged",T.hret.std().round(3),"mean raw",(100*T.ret.mean()).round(2),"hedged",(100*T.hret.mean()).round(2)); out.append(T)
    A=pd.concat(out).reset_index(drop=True); A.to_pickle("M5.pkl"); pd.set_option("display.width",240); L=A[(A.left>=600)&(A.left<=np.where(A.kind=="1h",3000,12600))].reset_index(drop=True); B=[-1,-.1,-.05,-.03,-.02,-.01,0,.01,.02,.03,.05,.1,1]
    print("all takers"); print(L.groupby(pd.cut(L.edge,B),observed=True).apply(row,include_groups=False).round(2).to_string())
    f=L[L.q>=.5]; print("favourites (price 50c+)"); print(f.groupby(pd.cut(f.edge,B),observed=True).apply(row,include_groups=False).round(2).to_string())
    f=L[L.q<.5]; print("underdogs (price under 50c)"); print(f.groupby(pd.cut(f.edge,B),observed=True).apply(row,include_groups=False).round(2).to_string())
    for k in ("1h","4h"):
        for c in ("btc","eth"): f=L[(L.kind==k)&(L.coin==c)&(L.edge>=.02)&(L.edge<.1)]; print(k,c,"edge 2-10c",row(f).round(2).to_dict())
    g=L.assign(b=(L.left//600)).sample(frac=1,random_state=1).drop_duplicates(["wid","b"]); ll=lambda p:-np.mean(np.where(g.won>0,np.log(np.clip(p,1e-3,1)),np.log(np.clip(1-p,1e-3,1)))); print("log loss",{"old fair":ll(g.pc0).round(4),"new fair":ll(g.pc).round(4),"price":ll(g.q).round(4),"half and half":ll((g.pc+g.q)/2).round(4),"n":len(g)})
