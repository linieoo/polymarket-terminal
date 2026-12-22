"""A slow bot on prices real takers paid: buys $50 when a taker just paid a price our fair value says is cheap; at most one buy per market per `gap` hours."""
import sys; sys.path.insert(0,"/home/user/audit/slow"); import numpy as np, pandas as pd
def pick(T,emin,qlo,qhi,gap=6.,lmin=10,lmax=2880,maxn=3,ev_max=300.,usd=50.,side=None):
    X=T[(T.edge>=emin)&(T.q>=qlo)&(T.q<=qhi)&(T.left>=lmin)&(T.left<=lmax)&(T["size"]*T.q>=5)]
    if side is not None: X=X[X.yes==side]
    X=X.sort_values("ts"); last={}; cnt={}; ev={}; keep=np.zeros(len(X),bool); m=X.market.values; e=X.event.values; t=X.ts.values; y=X.yes.values
    for i in range(len(X)):
        k=(m[i],y[i])
        if (m[i],not y[i]) in cnt or cnt.get(k,0)>=maxn or t[i]-last.get(k,-1e18)<gap*3600 or ev.get(e[i],0)+usd>ev_max: continue
        keep[i]=True; last[k]=t[i]; cnt[k]=cnt.get(k,0)+1; ev[e[i]]=ev.get(e[i],0)+usd
    P=X[keep].copy(); P["sh"]=usd/P.q; P["pnl"]=P.ret*P.sh; P["hpnl"]=P.hret*P.sh; return P
def line(P,nm,by="event",usd=50.):
    if len(P)<5: print(f"{nm:46s} {len(P)} buys"); return
    d=P.groupby(pd.to_datetime(P["T"],unit="s").dt.date).agg(p=("pnl","sum"),h=("hpnl","sum")); days=(P["T"].max()-P["T"].min())/86400+1; d=d.reindex(pd.date_range(d.index.min(),d.index.max()).date).fillna(0); c=d.p.cumsum(); dd=(c.cummax().clip(lower=0)-c).max(); t=lambda v:v.mean()/v.std()*len(v)**.5; half=P["T"]<1795600000; tie=(P.ts-0).values; hold=P.left.mean()/60
    print(f"{nm:46s} {len(P):5d} buys {len(P)/days:4.1f}/day price {P.q.mean():.3f} fair {P.f.mean():.3f} won {P.won.mean():.3f} hold {hold:4.0f}h | {100*P.pnl.sum()/(len(P)*usd):+.2f}% a buy (t {t(d.p):+.1f}), hedged {100*P.hpnl.sum()/(len(P)*usd):+.2f}% (t {t(d.h):+.1f}) | ${P.pnl.sum()/days:+.1f}/day, worst day ${d.p.min():.0f}, deepest fall ${dd:.0f} | halves {100*P.pnl[half].sum()/(max(1,half.sum())*usd):+.1f}% / {100*P.pnl[~half].sum()/(max(1,(~half).sum())*usd):+.1f}%, hedged {100*P.hpnl[half].sum()/(max(1,half.sum())*usd):+.1f} / {100*P.hpnl[~half].sum()/(max(1,(~half).sum())*usd):+.1f}")
if __name__=="__main__":
    T=pd.concat([pd.read_pickle(f"/home/user/audit/slow/J-{a}.pkl") for a in sys.argv[1:]]); print(sys.argv[1:],len(T))
    for qlo,qhi in ((.9,.98),(.8,.98),(.6,.98),(.3,.7),(.02,.2),(.02,.98)):
        for e in (.01,.02,.03,.05): line(pick(T,e,qlo,qhi),f"price {qlo}-{qhi} edge>={e}")
    for l0,l1 in ((10,60),(60,240),(240,1440),(1440,2880),(2880,10080)): line(pick(T,.02,.85,.98,lmin=l0,lmax=l1),f"price .85-.98 edge>=.02, {l0}-{l1} min left")
