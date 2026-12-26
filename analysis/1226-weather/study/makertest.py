"""resting orders at our fair price less a margin: filled only when a real taker traded THROUGH our price (87 days of every trade).  makertest.py day.pkl [weight of the market]"""
import sys; fn=sys.argv[1]; mw=float(sys.argv[2]) if len(sys.argv)>2 else 0.; sys.argv=["x",fn]
from dayeval import *
D=load(fn); ev=D.ev.values; PM=chances(D); H=D.h.values.astype(int); key=ev.astype("int64")*200+(H+60); o=np.argsort(key); key=key[o]; PM=PM[o]; view=D.iloc[o].reset_index(drop=True)
if mw>0:
    q=mids(view.ev.values,view.tau.values.astype("int64")); s=q.sum(1); ok=np.isfinite(s)&(s<1.5)&(s>.7); Q=np.where(ok[:,None],q/s[:,None],np.nan); PM=np.where(ok[:,None],pool(PM,np.nan_to_num(Q,nan=1e-4),[1-mw,mw]),np.nan)
T=pd.read_pickle("trades.pkl"); T=T[T.ev.isin(np.unique(ev))&(T.h>=-36)&(T.h<23)].sort_values("ts"); k=T.ev.values.astype("int64")*200+np.floor(T.h.values-60/3600.).astype(int)+60; i=np.searchsorted(key,k); i=np.minimum(i,len(key)-1); hit=key[i]==k; T=T[hit]; i=i[hit]; print("trades with a view of ours:",len(T))
pyes=PM[i,T.mk.values.astype(int)]; z_yes=~T.bet.astype(bool).values; fair=np.where(z_yes,pyes,1-pyes); px=1-T.c.values.astype(float); won=np.where(z_yes,(T.w.values==T.mk.values),(T.w.values!=T.mk.values)).astype(float); base=pd.DataFrame(dict(ev=T.ev.values,mk=T.mk.values,z=z_yes,h=T.h.values,ts=T.ts.values,fair=fair,px=px,won=won,size=T["size"].values,d=T.date.values,kind=T.kind.values))
for kind in ("lowe","high"):
    for h0,h1 in ((-36,-12),(-12,0),(0,8),(8,16)):
        for m in (.03,.05,.08,.12):
            x=base[(base.kind==kind)&(base.h>=h0)&(base.h<h1)&np.isfinite(base.fair)]; b=np.floor((x.fair-m)*100+1e-9)/100; g=(b>=.03)&(b<=.95)&(x.px<b-.0051); x=x[g].assign(b=b[g]); x["sh"]=np.minimum(x["size"],20/x.b); x["usd"]=x.sh*x.b; x["cum"]=x.groupby(["ev","mk","z"]).usd.cumsum(); x=x[x.cum<=25]; 
            if len(x)<30: continue
            x["pnl"]=x.sh*(x.won-x.b); dd=x.groupby("d").pnl.sum(); print(f"{kind} {h0}..{h1} h, {100*m:.0f}c under our price: {len(x)} fills, {x.ev.nunique()} markets, ${x.usd.sum():.0f} at {x.usd.sum()/x.sh.sum():.2f}, won {100*(x.won*x.sh).sum()/x.sh.sum():.0f}%, {100*x.pnl.sum()/x.usd.sum():+.1f}% = ${x.pnl.sum()/dd.size:+.0f} a day (t {dd.mean()/dd.std()*dd.size**.5:.1f}, days up {(dd>0).sum()}/{dd.size}); trades were {100*((x.fair-x.px).mean()):.0f}c under our price")
