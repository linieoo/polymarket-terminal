"""noonsim2 with real sizes on the way out: a taker who buys 10 shares buys 10 of ours and no more, first bought first sold; the rest waits or is held to the end. Also: what our own orders do to each other"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import noonsim2 as n
A=n.A; days=n.days; mk=A.market.values; s=np.r_[0,np.nonzero(mk[1:]!=mk[:-1])[0]+1,len(mk)]; LOC={mk[a]:(a,b) for a,b in zip(s[:-1],s[1:])}; TS=A.ts.values; YES=A.yes.values; Qv=A.q.values; SZ=A["size"].values.astype(float); HR=(A.ret-A.hret).values
def exits(P,y=.02,wait=1,take=1.):
    """take: the part of a taker's shares that we get (1: we are first at our price)"""
    ask=np.ceil((A.f.values+y)*100-1e-9)/100; ok=(Qv>=ask+.004)&(ask<.99); P=P.sort_values("ts",kind="stable").reset_index(drop=True); N=len(P); pnl=np.zeros(N); hh=np.zeros(N); out=P["T"].values.astype(float).copy(); sold=np.zeros(N)
    sh=(P.u/P.q).values; ts=P.ts.values; q=P.q.values; fee=P.fee.values; h=P.h.values; won=P.won.values
    for (m,yes),I in P.groupby(["market","yes"]).indices.items():
        a,b=LOC[m]; H=a+np.nonzero(ok[a:b]&(YES[a:b]==yes)&(TS[a:b]>=ts[I[0]]+wait))[0]; left={i:sh[i] for i in I}; queue=[]; j=0; last=out[I].copy()
        for k in H:
            while j<len(I) and ts[I[j]]+wait<=TS[k]: queue.append(I[j]); j+=1
            r=SZ[k]*take
            while queue and r>1e-9:
                i=queue[0]; x=min(left[i],r); pnl[i]+=x*(ask[k]-q[i]-fee[i]); hh[i]+=x*(h[i]-HR[k]); left[i]-=x; r-=x; sold[i]+=x
                if left[i]<1e-9: out[i]=TS[k]; queue.pop(0)
        for i in I:
            if left[i]>1e-9: pnl[i]+=left[i]*(won[i]-q[i]-fee[i]); hh[i]+=left[i]*h[i]
    P["pnl"]=pnl/sh; P["hh"]=hh/sh; P["out"]=out; P["sold"]=sold/sh; return P
def show(nm,P):
    w=P.u/P.q; raw=(P.pnl*w).groupby(P["T"]).sum(); fr=((P.pnl-.9*P.hh)*w).groupby(P["T"]).sum(); k=len(raw); print(f"{nm:34s} {len(P)/days:5.1f}/day ${P.u.sum()/days:5.0f} | raw {raw.sum()/days:+6.1f}/day sd {raw.std():4.0f} up {100*(raw>0).mean():.0f}% worst {raw.min():.0f} | direction-free {fr.sum()/days:+6.1f}/day (t {fr.mean()/fr.std()*k**.5:.1f}) = {100*fr.sum()/P.u.sum():+.1f}% | sold by limit {100*(P.sold*P.u).sum()/P.u.sum():.0f}% of the money",flush=True)
if __name__=="__main__":
    for usd in (20.,50.,100.):
        P0=n.slopes(n.trades(usd=usd)); n.show(f"${usd:.0f} old way, limit ${4*usd:.0f}",n.sim(P0,4*usd))
        for take in (1.,.5):
            P=exits(P0.copy(),take=take); K=n.sim(P,4*usd); K2=exits(K.copy(),take=take); show(f"${usd:.0f} real sizes, we get {take:.0%}",K2)
