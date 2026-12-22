"""Which days-ahead buys earn: gaps the coin opened (the market is slow) or gaps the market opened (somebody pushed the price)?  far11.py -> table, far/rec11-*.pkl"""
import sys, json; import numpy as np, pandas as pd, far9, warnings; warnings.filterwarnings("ignore")
from calm2 import later
from concurrent.futures import ProcessPoolExecutor
ND=far9.ND
def rec(a):
    kind,c,o=a; A=pd.read_pickle(f"far/{kind}-{c}-d.pkl").sort_values("ts",kind="stable").reset_index(drop=True); A["yes"]=A.yes.astype(bool); W=14400; z=1 if kind=="hit" else 0; f,ok=far9.fairs(A,dict(W=W,z=z),kind); q=A.q.values; y=A.yes.values
    fy=np.clip(np.where(y,A.f,1-A.f),.0005,.9995); qy=np.clip(np.where(y,q,1-q),.0005,.9995)
    if z: mf,mq=far9.mean(A,ND.ppf(fy),W),far9.mean(A,ND.ppf(qy),W); g=mf-mq; coin=(ND.cdf(ND.ppf(fy)-g)-ND.cdf(np.nan_to_num(mf-g))); mkt=ND.cdf(np.nan_to_num(mq))-qy     # in cents of Yes
    else: mf,mq=far9.mean(A,fy,W),far9.mean(A,qy,W); coin=fy-mf; mkt=mq-qy
    coin,mkt=np.where(y,coin,-coin),np.where(y,mkt,-mkt)
    fr=A.fee.fillna(.01).values; fee=fr*q*(1-q); H=A.left.values/60; h0,h1=(3,72) if kind!="hit" else (0,2000); won=A.won.values.astype(float); mv=(A.ret-A.hret).values; hret=A.hret.values; opp=o.get("opp")
    ex=ok&(f-q-fee>=-.01); qb,fb,sb,wb,sz=(1-q+.01,1-f,~y,1-won,np.full(len(A),1e6)) if opp else (q,f,y,won,A["size"].values); feb=fr*qb*(1-qb); en=ok&(H>=h0)&(H<h1)&(fb-qb-feb>=.02)&(qb>=.1)&(qb<=.95); cb,mb=(-coin,-mkt) if opp else (coin,mkt)
    if o.get("late"): en&=later(A.market.values,sb,A.ts.values,en,2.); ex&=later(A.market.values,y,A.ts.values,ex,2.)
    M,ts,zs,T=A.market.values,A.ts.values,A["size"].values,A["T"].values; pos={}; last={}; R=[]
    for i in np.nonzero(en|ex)[0]:
        if ex[i]:
            k=(M[i],not y[i]); p=pos.get(k)
            if p and p[0]>1e-6:
                x=min(p[0],zs[i]); d=p[1]*x/p[0]; r=p[4]; r[8]+=x*(1-q[i]-fee[i])-d; r[9]+=x*hret[i]; p[1]-=d; p[0]-=x
                if p[0]<=1e-6: r[10]=ts[i]-r[1]; del pos[k]
                continue
        if en[i] and ts[i]>=last.get(M[i],-1e12)+60:
            k=(M[i],bool(sb[i])); p=pos.get(k); x=min((20-(p[1] if p else 0.))/qb[i],sz[i])
            if x*qb[i]<1: continue
            if p is None: r=[M[i],ts[i],H[i],qb[i],fb[i]-qb[i]-feb[i],cb[i],mb[i],0.,0.,0.,np.nan,A.event.values[i]]; R.append(r); p=pos[k]=[0.,0.,T[i],wb[i],r]
            p[0]+=x; p[1]+=x*(qb[i]+feb[i]); last[M[i]]=ts[i]; r=p[4]; r[7]+=x*qb[i]; r[9]+=x*((wb[i]-qb[i]-feb[i])-(-mv[i] if opp else mv[i]))
    for p in pos.values(): p[4][8]+=p[0]*p[3]-p[1]
    return pd.DataFrame(R,columns=["m","ts","H","q","gap","coin","mkt","put","pnl","hed","held","ev"]).assign(kind=kind,c=c)
def line(g): 
    e=g.groupby("ev").hed.sum(); return f"{len(g)/51:5.1f}/day ${g.put.sum()/51:5.0f} plain {g.pnl.sum()/51:+6.1f} = {100*g.pnl.sum()/g.put.sum():+5.1f}% | no direction {100*g.hed.sum()/g.put.sum():+5.1f}% (t {e.sum()/((e**2).sum())**.5:+.1f})"
if __name__=="__main__":
    J=[(k,c,o) for o in ({},{"late":1},{"opp":1}) for k in ("above","between","hit") for c in ("btc","eth")]
    with ProcessPoolExecutor(4) as ex: L=list(ex.map(rec,J))
    for n,nm in enumerate(("first","late","against")):
        P=pd.concat(L[6*n:6*n+6]); P.to_pickle(f"far/rec11-{nm}.pkl"); s=P.coin/(P.coin+P.mkt).where((P.coin+P.mkt).abs()>.001); print("==",nm,line(P))
        for lo,hi,t in ((-9,.0,"the coin moved against the buy, the market fell more"),(.0,.35,"mostly the market"),(.35,.65,"both"),(.65,1.,"mostly the coin"),(1.,9,"the coin moved, the market went the other way")): 
            for kd in ("strikes","hit"): g=P[(s>lo)&(s<=hi)&((P.kind=="hit")==(kd=="hit"))]; print(f"   {t:54s} {kd:8s}",line(g) if len(g)>30 else len(g))
