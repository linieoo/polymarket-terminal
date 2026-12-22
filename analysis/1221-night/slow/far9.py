"""How to take the usual gap out far from the end: in cents (as v23), on the normal curve ("z":1), or as a ratio of volatilities for "hit" markets ("z":2).
far9.py '{"z":1,"m":0.02,"late":0,"opp":0,"usd":20,"kinds":[...]}' ...   booked by day, 31 Oct - 20 Dec"""
import sys, json; import numpy as np, pandas as pd, adjb, warnings; warnings.filterwarnings("ignore")
from scipy.stats import norm as ND
from calm2 import later
from concurrent.futures import ProcessPoolExecutor
DAYS=pd.date_range("2026-10-31","2026-12-20")
def mean(A,g,W,skip=3,nmin=3):
    """mean of g (in terms of Yes) over the trades W..skip s before each, per market"""
    B=A.assign(f=np.where(A.yes,g,0.),q=np.where(A.yes,0.,g)); r=adjb.base(B,W=W,skip=skip,nmin=nmin); return np.where(A.yes,r,-r)
def fairs(A,o,kind):
    """our price for the side of each trade, the usual gap to the market taken out"""
    W=o.get("W",3600); lam=o.get("lam",1.); z=o.get("z",0); f=np.clip(A.f.values,.0005,.9995); q=np.clip(A.q.values,.0005,.9995); y=A.yes.values; fy,qy=np.where(y,f,1-f),np.where(y,q,1-q)
    if not z: r=mean(A,fy-qy,W); a=fy-lam*np.nan_to_num(r)
    elif z==2 and kind=="hit": df,dq=-ND.ppf(fy/2),-ND.ppf(qy/2); r=mean(A,np.log(np.clip(dq,.02,9)/np.clip(df,.02,9)),W); a=2*ND.cdf(-df*np.exp(lam*np.nan_to_num(r)))
    else: r=mean(A,ND.ppf(fy)-ND.ppf(qy),W); a=ND.cdf(ND.ppf(fy)-lam*np.nan_to_num(r))
    a=np.clip(a,.001,.999); return np.where(y,a,1-a),np.isfinite(r)
def book(a):
    kind,c,o=a; o={**o,**(o.get("H",{}) if kind=="hit" else {})}; A=pd.read_pickle(f"far/{kind}{'oct' if o.get('oct') else ''}-{c}{'-last' if o.get('last') else ''}.pkl").sort_values("ts",kind="stable").reset_index(drop=True); A["yes"]=A.yes.astype(bool); f,ok=fairs(A,o,kind); q=A.q.values; fr=A.fee.fillna(.01).values; fee=fr*q*(1-q); H=A.left.values/60; h0,h1=(3,72) if kind!="hit" else (o.get("hh",0),2000); m=o.get("m",.02); y=o.get("y",.01); inn=ok&(H>=o.get("lo",h0))&(H<o.get("hi",h1)); yes=A.yes.values; won=A.won.values.astype(float); ret=A.ret.values; hret=A.hret.values; mv=ret-hret
    ex=ok&(f-q-fee>=y)
    if o.get("opp"): qb=1-q+.01; fb=1-f; sb=~yes; wb=1-won; sz=np.full(len(A),1e6)
    else: qb,fb,sb,wb,sz=q,f,yes,won,A["size"].values
    feb=fr*qb*(1-qb); en=inn&(fb-qb-feb>=m)&(qb>=o.get("q0",.1))&(qb<=o.get("q1",.95))
    if o.get("late"): en&=later(A.market.values,sb,A.ts.values,en,2.); ex&=later(A.market.values,yes,A.ts.values,ex,2.)
    M,ts,zs,T,ev=A.market.values,A.ts.values,A["size"].values,A["T"].values,A.event.values; pos={}; last={}; R=[]; C=[]; usd=o.get("usd",20.)
    for i in np.nonzero(en|ex)[0]:
        if ex[i]:
            p=pos.get((M[i],not yes[i]))
            if p and p[0]>1e-6: x=min(p[0],zs[i]); d=p[1]*x/p[0]; C.append((ts[i],-d)); R.append((ts[i],x*(1-q[i]-fee[i])-d,0.,x*hret[i],ev[i])); p[1]-=d; p[0]-=x; continue
        if en[i] and ts[i]>=last.get(M[i],-1e12)+60:
            k=(M[i],bool(sb[i])); p=pos.get(k); x=min((usd-(p[1] if p else 0.))/qb[i],sz[i])
            if x*qb[i]<1: continue
            if p is None: p=pos[k]=[0.,0.,T[i],wb[i],ev[i]]
            p[0]+=x; p[1]+=x*(qb[i]+feb[i]); C.append((ts[i],x*(qb[i]+feb[i]))); last[M[i]]=ts[i]; h=(wb[i]-qb[i]-feb[i])-(-mv[i] if o.get("opp") else mv[i]); R.append((ts[i],0.,x*qb[i],x*h,ev[i]))
    for p in pos.values():
        if p[0]>1e-6: R.append((p[2],p[0]*p[3]-p[1],0.,0.,p[4])); C.append((p[2],-p[1]))
    return (R,C) if o.get('cap') else R
def run(o):
    R=[x for k in o.get("kinds",("above","between","hit","daily")) for c in ("btc","eth") for x in book((k,c,o))]; D=pd.DataFrame(R,columns=["ts","pnl","put","hed","ev"]); e=D.groupby("ev").hed.sum(); n=(D.put>0).sum()/51; D=D.groupby(pd.to_datetime(D.ts//86400*86400,unit="s"))[["pnl","put","hed"]].sum().reindex(DAYS if not o.get("oct") else pd.date_range("2026-10-01","2026-10-31"),fill_value=0.); x=D.pnl; l=x["2026-12-05":]
    return f"{json.dumps(o)[1:-1]:62s} {n:5.1f} buys ${D.put.mean():5.0f}/day | plain {x.mean():+6.1f} sd {x.std():3.0f} up {100*(x>0).mean():3.0f}% worst {x.min():5.0f} t {x.mean()/x.std()*len(x)**.5:4.1f} = {100*x.sum()/D.put.sum():+4.1f}% | no direction {D.hed.mean():+6.1f} = {100*D.hed.sum()/D.put.sum():+4.1f}% (t {e.sum()/((e**2).sum())**.5:.1f}) | since 5 Dec {l.mean():+5.0f}"
if __name__=="__main__":
    J=[json.loads(x) for x in sys.argv[1:]]
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(run,J): print(r,flush=True)
