"""the same rule on the price history (before the recorded books): every 10 minutes Kalshi's price of that minute against Polymarket's middle price,
offers assumed at the middle + half the usual spread.  Only until noon UTC of the day (there the history ends).  kalhist.py kind [w] [extra cost c]"""
import sys; KIND=sys.argv[1]; WP=float(sys.argv[2]) if len(sys.argv)>2 else .5; XC=float(sys.argv[3]) if len(sys.argv)>3 else 0.; sys.argv=["x"]
from kmin import *
import os
FN=f"kalhist_{KIND}.pkl"; new=max(os.path.getmtime(f) for f in glob.glob(DIR+"*.gz"))
if not os.path.exists(FN) or os.path.getmtime(FN)<new:
    O=[o for o in load_min(("old","new")) if o.kind==KIND and o.ev>=0 and len(o.t)]; R=pd.read_pickle("reports.pkl"); RG={s:(g.t.values,g.v.values/10.) for s,g in R.sort_values("t").groupby("st")}
    K=pd.read_pickle("day_kal2.pkl"); off=K.drop_duplicates(["st","kind","d"]).set_index(["st","kind","d"])[["off","osd","D"]]; rows=[]
    for o in O:
        if (o.st,o.kind,o.d) not in off.index: continue
        t0,t1=int(meta.t0[o.ev]),int(meta.t1[o.ev]); noon=dt.datetime(o.d.year,o.d.month,o.d.day,11,50,tzinfo=dt.timezone.utc).timestamp(); ts=np.arange(t0-14*3600,min(t0+17*3600,noon),600); i=at(o,ts,20); ok=(i>=0)&(ts-o.t[np.maximum(i,0)]<3*3600)
        if not ok.any(): continue
        mu,sd,s=fit_many(o,o.q[np.maximum(i,0)]); of,osd,D_=off.loc[(o.st,o.kind,o.d)]; rt,rv=RG[o.st]; a=np.searchsorted(rt,t0); M=np.full(len(ts),np.nan)
        for j,t in enumerate(ts):
            n=np.searchsorted(rt,t-240)
            if n>a: M[j]=rv[a:n].max() if o.kind=="high" else rv[a:n].min()
        rows.append(pd.DataFrame(dict(ev=o.ev,st=o.st,d=o.d,kind=o.kind,t=ts,h=(ts-t0)/3600.,kf=np.where(ok,mu,np.nan),ksd=sd/1.8,M=M,off=of,osd=osd,D=D_)))
    X=pd.concat(rows,ignore_index=True); X["w"]=meta.w.reindex(X.ev).values; X=X[X.kf.notna()&X.w.notna()].reset_index(drop=True); X["w"]=X.w.astype(int); X["mu"]=(X.kf-32)/1.8-X.off; X["sh"]=0.; X["fa"]=1.; X["sd"]=np.sqrt(X.ksd**2+X.osd**2); q=mids(X.ev.values,X.t.values.astype("int64")); X["q"]=list(q); X["hs"]=list(half_spread(X,q)); X.to_pickle(FN)
X=pd.read_pickle(FN)
if KIND=="high": X=X[~X.st.isin(["KORD","KLGA"])]
X=X.reset_index(drop=True); q=np.array(X.q.tolist()); hs=np.array(X.hs.tolist()); s=q.sum(1); ok=np.isfinite(q).all(1)&(s>.75)&(s<(1.4 if KIND=="high" else 2.5)); X=X[ok].reset_index(drop=True); q,hs=q[ok],hs[ok]; P=chances(X); W=X.w.values; a=q+hs+XC; b=q-hs-XC
lo=lambda p:np.log(np.clip(p,.004,.996)/(1-np.clip(p,.004,.996))); FP=1/(1+np.exp(-(WP*lo(q)+(1-WP)*lo(P)))); out=[]
for yes in (1,0):
    c=a if yes else 1-b; p=FP if yes else 1-FP; g=p-c-fee(c); i,j=np.where((c>.03)&(c<.95)&(g>.0)); out.append(pd.DataFrame(dict(ev=X.ev.values[i],st=X.st.values[i],mk=j,side="Yes" if yes else "No",d=X.d.values[i],h=X.h.values[i],t=X.t.values[i],c=c[i,j],p=p[i,j],g=g[i,j],won=((W[i]==j)==bool(yes)).astype(float))))
L=pd.concat(out); L["e"]=L.won-L.c-fee(L.c); L=L.sort_values("t"); L["per"]=pd.cut(pd.to_datetime(L.d),pd.to_datetime(["2026-10-01","2026-11-10","2026-11-28","2026-12-17","2027-01-01"]),right=False,labels=["to 9 Nov","to 27 Nov","to 16 Dec","17-26 Dec"])
def line(x,nm):
    if len(x)<12: return
    z=x.groupby("d").e.sum(); se=np.sqrt((z**2).sum())/len(x); u=20*(x.e/x.c); print(f"  {nm:26s} {len(x):4d} bets, paid {x.c.mean():.2f} said {x.p.mean():.2f} won {x.won.mean():.2f} {100*x.e.mean():+5.1f}c (t {x.e.mean()/se:+.1f}) {100*(x.e/x.c).mean():+4.0f}% | $20: {u.sum()/X.d.nunique():+.0f} a day, days up {(z>0).sum()}/{len(z)} | "+" ".join(f"{k}: {100*g.e.mean():+.1f}c({len(g)})" for k,g in x.groupby("per",observed=True) if len(g)>5))
print(KIND,"weight of Polymarket's price",WP,"extra cost",XC,"|",X.ev.nunique(),"markets,",X.d.nunique(),"days",X.d.min(),X.d.max())
for h0,h1 in ((-14,-6),(-6,0),(0,8),(-14,8)):
    for e0 in (.02,.04,.07):
        g=L[(L.h>=h0)&(L.h<h1)&(L.g>=e0)]
        for nm in ("Yes","No"): line(g[g.side==nm].drop_duplicates(["ev","mk"]),f"{h0}..{h1} edge {e0}+ {nm}")
