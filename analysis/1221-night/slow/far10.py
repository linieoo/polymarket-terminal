"""v27's rule over all markets together, with a limit on how many dollars all open positions gain or lose when the coins move 1 % ("cap"; Bitcoin and Ether added up, Ether times "eb").
far10.py '{"cap":10,"late":0,"opp":0,"usd":20}' ...   booked by day"""
import sys, json; import numpy as np, pandas as pd, far9, warnings; warnings.filterwarnings("ignore")
from calm2 import later
from concurrent.futures import ProcessPoolExecutor
def table(o):
    L=[]
    for kind in ("above","between","hit"):
        for c in ("btc","eth"):
            A=pd.read_pickle(f"far/{kind}-{c}-d.pkl").sort_values("ts",kind="stable").reset_index(drop=True); A["yes"]=A.yes.astype(bool); z=dict(W=o.get("W",14400),z=1 if kind=="hit" else 0); f,ok=far9.fairs(A,z,kind); q=A.q.values; fr=A.fee.fillna(.01).values; fee=fr*q*(1-q); H=A.left.values/60; h0,h1=(3,72) if kind!="hit" else (0,2000); yes=A.yes.values; won=A.won.values.astype(float); mv=(A.ret-A.hret).values
            ex=ok&(f-q-fee>=o.get("y",-.01)); opp=o.get("opp"); qb,fb,sb,wb,sz=(1-q+.01,1-f,~yes,1-won,np.full(len(A),1e6)) if opp else (q,f,yes,won,A["size"].values); feb=fr*qb*(1-qb); en=ok&(H>=h0)&(H<h1)&(fb-qb-feb>=o.get("m",.02))&(qb>=.1)&(qb<=.95)
            if o.get("late"): en&=later(A.market.values,sb,A.ts.values,en,2.); ex&=later(A.market.values,yes,A.ts.values,ex,2.)
            L.append(pd.DataFrame(dict(m=A.market,c=c,ev=A.event,ts=A.ts,yes=yes,q=q,z=A["size"],fee=fee,T=A["T"],hret=A.hret,mv=mv,dl=A.dl*(o.get("eb",1.) if c=="eth" else 1.),en=en,ex=ex,qb=qb,feb=feb,sb=sb,wb=wb,szb=sz)))
    return pd.concat(L).sort_values("ts",kind="stable").reset_index(drop=True)
def run(o):
    A=table(o); usd,cap=o.get("usd",20.),o.get("cap",1e9); m,_=pd.factorize(A.m); ts,yes,q,z,fee,T,hret,mv,dl,en,ex,qb,feb,sb,wb,szb,ev=[A[k].values for k in ("ts","yes","q","z","fee","T","hret","mv","dl","en","ex","qb","feb","sb","wb","szb","ev")]; pos={}; last={}; R=[]; cur=np.zeros(m.max()+1); X=[]; opp=bool(o.get("opp")); ends=[]; skipped=0; byend=[]
    held={}  # market -> net Yes shares
    for i in range(len(ts)):
        k=m[i]; cur[k]=dl[i]
        if not(en[i] or ex[i]): continue
        t=ts[i]
        for h in [h for h,(n,e) in held.items() if e<=t]: del held[h]
        if ex[i]:
            p=pos.get((k,not yes[i]))
            if p and p[0]>1e-6:
                x=min(p[0],z[i]); d=p[1]*x/p[0]; R.append((t,x*(1-q[i]-fee[i])-d,0.,x*hret[i],ev[i])); p[1]-=d; p[0]-=x
                if k in held: held[k][0]-=x if not yes[i] else -x
                continue
        if en[i] and t>=last.get(k,-1e12)+60:
            s=bool(sb[i]); p=pos.get((k,s)); x=min((usd-(p[1] if p else 0.))/qb[i],szb[i])
            if x*qb[i]<1: continue
            if cap<1e8:
                net=sum(n*cur[h] for h,(n,e) in held.items()); add=(x if s else -x)*dl[i]
                if abs(net+add)>cap and abs(net+add)>abs(net): skipped+=1; continue
            if p is None: p=pos[k,s]=[0.,0.,T[i],wb[i],ev[i]]
            p[0]+=x; p[1]+=x*(qb[i]+feb[i]); last[k]=t; h=held.setdefault(k,[0.,T[i]]); h[0]+=x if s else -x; R.append((t,0.,x*qb[i],x*((wb[i]-qb[i]-feb[i])-(-mv[i] if opp else mv[i])),ev[i])); X.append(abs(sum(n*cur[h_] for h_,(n,e) in held.items())))
    for p in pos.values():
        if p[0]>1e-6: R.append((p[2],p[0]*p[3]-p[1],0.,0.,p[4]))
    D=pd.DataFrame(R,columns=["ts","pnl","put","hed","ev"]); e=D.groupby("ev").hed.sum(); n=(D.put>0).sum()/51; D=D.groupby(pd.to_datetime(D.ts//86400*86400,unit="s"))[["pnl","put","hed"]].sum().reindex(far9.DAYS,fill_value=0.); x=D.pnl; l=x["2026-12-05":]; w=x.groupby(np.arange(len(x))//7).sum()
    return f"{json.dumps(o)[1:-1]:44s} {n:5.1f} buys ${D.put.mean():5.0f}/day (skipped {skipped/51:4.0f}) | plain {x.mean():+6.1f} sd {x.std():3.0f} up {100*(x>0).mean():3.0f}% worst {x.min():5.0f} t {x.mean()/x.std()*len(x)**.5:4.1f} = {100*x.sum()/D.put.sum():+4.1f}% | no direction {D.hed.mean():+6.1f} = {100*D.hed.sum()/D.put.sum():+4.1f}% (t {e.sum()/((e**2).sum())**.5:.1f}) | since 5 Dec {l.mean():+5.0f} | exposure after a buy: median ${np.median(X):.0f}, 95% ${np.quantile(X,.95):.0f} | weeks "+" ".join(f"{v:+.0f}" for v in w)
if __name__=="__main__":
    J=[json.loads(x) for x in sys.argv[1:]]
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(run,J): print(r,flush=True)
