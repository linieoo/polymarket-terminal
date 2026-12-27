"""minute version of the test on real Polymarket trades: a taker's trade shows an offer; do we want it, by Kalshi's price of half a minute before and Polymarket's own middle price
of up to 5 minutes before?  One buy per range and side.  kaltape2.py kind [w of Polymarket's price] [stations out] [parts]   -> kaltape2_KIND.pkl holds all trades with Kalshi's chance"""
import sys,os; KIND=sys.argv[1]; WP=float(sys.argv[2]) if len(sys.argv)>2 else .5; OUT=sys.argv[3].split(",") if len(sys.argv)>3 else []; sys.argv=["x"]
from kmin import *
FN=f"kaltape2_{KIND}.pkl"; new=max(os.path.getmtime(f) for f in glob.glob(DIR+"*.gz"))
if not os.path.exists(FN) or os.path.getmtime(FN)<new:
    O={o.ev:o for o in load_min(("old","new")) if o.kind==KIND and o.ev>=0 and len(o.t)}; R=pd.read_pickle("reports.pkl"); RG={s:(g.t.values,g.v.values/10.) for s,g in R.sort_values("t").groupby("st")}
    K=pd.read_pickle("day_kal2.pkl"); off=K.drop_duplicates(["st","kind","d"]).set_index(["st","kind","d"])[["off","osd"]]
    T=pd.read_pickle("trades.pkl"); T=T[(T.kind==KIND)&T.ev.isin(list(O))&(T.c>.03)&(T.c<.95)].copy(); T["t0"]=meta.t0.reindex(T.ev).values; T["h"]=(T.ts-T.t0)/3600.; T=T[(T.h>=-14)&(T.h<18)].sort_values(["ev","ts"]); rows=[]
    for ev,g in T.groupby("ev"):
        o=O[ev]
        if (o.st,KIND,o.d) not in off.index: continue
        ts=g.ts.values.astype("int64"); u,inv=np.unique(ts,return_inverse=True); i=at(o,u,30); ok=(i>=0)&(u-o.t[np.maximum(i,0)]<3*3600); ui,ii=np.unique(np.maximum(i,0),return_inverse=True); mu,sd,s=fit_many(o,o.q[ui]); mu,sd=mu[ii],sd[ii]; mu[~ok]=np.nan
        rt,rv=RG[o.st]; a=np.searchsorted(rt,g.t0.iloc[0]); n=np.searchsorted(rt,u-240); cm=np.array([np.nan if k<=a else (rv[a:k].max() if KIND=="high" else rv[a:k].min()) for k in n]); of,osd=off.loc[(o.st,KIND,o.d)]
        X=pd.DataFrame(dict(ev=ev,st=o.st,kind=KIND,mu=(mu-32)/1.8-of,sd=np.sqrt((sd/1.8)**2+osd**2),M=cm,sh=0.,fa=1.,h=(u-g.t0.iloc[0])/3600.)); X["d"]=o.d; good=X.mu.notna().values; P=np.full((len(X),11),np.nan)
        if good.any(): P[good]=chances(X[good].reset_index(drop=True))
        q=mids(np.full(len(u),ev),u-30); py=P[inv,g.mk.values]; m=q[inv,g.mk.values]; g=g.assign(k=np.where(g.bet==1,py,1-py),m=np.where(g.bet==1,m,1-m)); rows.append(g)
    X=pd.concat(rows,ignore_index=True); X.to_pickle(FN)
T=pd.read_pickle(FN); T=T[~T.ev.map(meta.st).isin(OUT)&T.k.notna()&T.m.notna()].sort_values("ts"); lo=lambda p:np.log(np.clip(p,.004,.996)/(1-np.clip(p,.004,.996))); T["c"]=T.c.astype(float); T["won"]=T.won.astype(float)
T["p"]=1/(1+np.exp(-(WP*lo(T.m)+(1-WP)*lo(T.k)))); T["g"]=T.p-T.c-fee(T.c); T["e"]=T.won-T.c-fee(T.c); T["per"]=pd.cut(pd.to_datetime(T.date),pd.to_datetime(["2026-10-01","2026-11-10","2026-11-28","2026-12-17","2027-01-01"]),right=False,labels=["to 9 Nov","to 27 Nov","to 16 Dec","17-26 Dec"])
def line(x,nm):
    if len(x)<15: return
    z=x.groupby("date").e.sum(); se=np.sqrt((z**2).sum())/len(x); print(f"  {nm:24s} {len(x):4d} bets, paid {x.c.mean():.2f} said {x.p.mean():.2f} won {x.won.mean():.2f} {100*x.e.mean():+5.1f}c (t {x.e.mean()/se:+.1f}) {100*(x.e/x.c).mean():+4.0f}% days up {(z>0).sum()}/{len(z)} | "+" ".join(f"{k}: {100*g.e.mean():+.1f}c({len(g)})" for k,g in x.groupby("per",observed=True) if len(g)>5))
if __name__=="__main__":
    print(KIND,"weight of Polymarket's price",WP,"without",OUT,"|",T.ev.nunique(),"markets")
    for h0,h1 in ((-14,-6),(-6,0),(0,5),(5,9),(9,13),(13,17),(-14,13)):
        for e0 in (.04,.07):
            g=T[(T.h>=h0)&(T.h<h1)&(T.g>=e0)]
            for nm,b in (("Yes",1),("No",0)): line(g[g.bet==b].drop_duplicates(["ev","mk"]),f"{h0}..{h1} edge {e0}+ {nm}")
