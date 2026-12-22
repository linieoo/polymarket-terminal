"""The calm rule far from the end: noon strikes 2-170 h before noon, "hit" markets. Fair price = ours less LAM of the usual gap to this market's trades of the last W seconds. One order a side, sold into any bid at fair - 1c.
far3.py '{"kinds":["above","between"],"h0":12,"h1":48,"lam":1,"W":600,"m":0.02,"late":0,"opp":0,"usd":20}' ..."""
import sys, json; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
from calm2 import later
import adjb
def one(kind,c,o):
    A=pd.read_pickle(f"far/{kind}-{c}"+(f"-{o[chr(97)+chr(103)+chr(101)]}" if o.get("age") else "")+".pkl").sort_values("ts",kind="stable").reset_index(drop=True); A["yes"]=A.yes.astype(bool); lam,W,m,usd=o.get("lam",1.),o.get("W",600.),o.get("m",.02),o.get("usd",20.); g=adjb.base(A,W=W,skip=3,nmin=o.get("nmin",3)); ok=np.isfinite(g); f=np.clip(A.f.values-lam*np.nan_to_num(g),.001,.999); q=A.q.values; fr=A.fee.fillna(.01).values; fee=fr*q*(1-q); H=A.left.values/60; day_h=A.hret.values; ret=A.ret.values
    inn=(H>=o.get("h0",2))&(H<o.get("h1",170))&ok; ex=(f-q-fee>=-o.get("y",.01))&ok; q0,q1=o.get("q0",.1),o.get("q1",.95); late=o.get("late",0)
    if o.get("opp"): qb=1-q+.01; fb=1-f; feb=fr*qb*(1-qb); hb=-(ret-0)*0+((1-(A.won.values))-qb-feb)-(-(ret-day_h)); rb=(1-A.won.values)-qb-feb; sb=~A.yes.values; szb=np.full(len(A),1e6)
    else: qb,fb,feb,hb,rb,sb,szb=q,f,fee,day_h,ret,A.yes.values,A["size"].values
    en=inn&(fb-qb-feb>=m)&(qb>=q0)&(qb<=q1)
    if late:
        en&=later(A.market.values,sb,A.ts.values,en,2.); ex&=later(A.market.values,A.yes.values,A.ts.values,ex,2.)
    M,ts,yes,sz,ev=A.market.values,A.ts.values,A.yes.values,A["size"].values,A.event.values; pos={}; last={}; R=[]
    for i in np.nonzero(en|ex)[0]:
        if ex[i]:
            p=pos.get((M[i],not yes[i]))
            if p and p[0]>1e-6:
                x=min(p[0],sz[i]); p[1]*=1-x/p[0]; p[0]-=x; R.append((ts[i],ev[i],0.,x*ret[i],x*day_h[i],ts[i]-p[2])); continue
        if en[i] and ts[i]>=last.get(M[i],-1e12)+60:
            k=(M[i],bool(sb[i])); p=pos.get(k); x=min((usd-(p[1] if p else 0.))/qb[i],szb[i])
            if x*qb[i]<1: continue
            if p is None: p=pos[k]=[0.,0.,ts[i]]
            p[0]+=x; p[1]+=x*(qb[i]+feb[i]); p[2]=ts[i]; last[M[i]]=ts[i]; R.append((ts[i],ev[i],x*qb[i],x*rb[i],x*hb[i],0.))
    return pd.DataFrame(R,columns=["ts","ev","put","raw","hed","held"]).assign(kind=kind,coin=c)
def run(o):
    P=pd.concat([one(k,c,o) for k in o["kinds"] for c in o.get("coins",("btc","eth"))]); d=pd.to_datetime(P.ts//86400*86400,unit="s"); D=P.groupby(d)[["put","raw","hed"]].sum().reindex(pd.date_range("2026-10-31","2026-12-20"),fill_value=0.); e=P.groupby("ev").hed.sum(); er=P.groupby("ev").raw.sum(); s=P[P.held>0].held; n=(P.put>0).sum()/51; h=D.hed; w=h[-6:]
    return f"{json.dumps(o)[1:-1]:112s} {n:5.1f} buys ${D.put.mean():5.0f}/day | plain {D.raw.mean():+6.1f} (t {er.sum()/((er**2).sum())**.5:+.1f}) | hedged {h.mean():+6.1f} = {100*h.sum()/max(D.put.sum(),1):+5.1f}% (t {e.sum()/((e**2).sum())**.5:+.1f}, up {100*(h>0).mean():.0f}% of days, worst {h.min():.0f}) | since 15 Dec {w.mean():+6.1f} | sold after {s.median()/60:.0f} min"
if __name__=="__main__":
    J=[json.loads(x) for x in sys.argv[1:]]
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(run,J): print(r,flush=True)
