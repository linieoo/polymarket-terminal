from base import *
from cmpm import probs, E, meta
pd.set_option("display.width",280); pd.set_option("display.max_columns",40)
w=sys.argv[1]; T=pd.read_pickle("trades.pkl"); x=T[T.wallet==w].sort_values("ts").copy(); x["pnl"]=(x.won-x.c.astype(float))*x["size"]; x["cost"]=x.c*x["size"]
P=pd.read_pickle("prices.pkl"); J=(P.ev.values.astype("int64")*16+P.mk.values)*(1<<34)+P.ts.values; pp=P.p.values
def allmid(ev,t):
    i=np.searchsorted(J,(ev*16+np.arange(11))*(1<<34)+int(t),side="right")-1; return np.where((i>=0)&((J[np.maximum(i,0)]>>34)==ev*16+np.arange(11)),pp[np.maximum(i,0)],np.nan)
R=pd.read_pickle("reports.pkl"); G={s:(g.t.values,g.v.values) for s,g in R.groupby("st")}
em={}
for l in (0,1):
    o=pd.read_pickle(f"emos_mx{l}.pkl"); em[l]={(a,b):(c,d) for a,b,c,d in zip(o.st,o.d,o.mu,o.sg)}
rows=[]
for r in x.itertuples():
    ev=r.ev; st=meta.st[ev]; e=E[ev]
    if r.date>dt.date(2026,12,17) or not isinstance(st,str) or st not in G: continue
    m=allmid(ev,r.ts-60); 
    if np.isnan(m).any(): continue
    q=m/m.sum(); c=np.array([ (a+b)/2 if a>-900 and b<900 else (b-.5 if a<=-900 else a+.5) for a,b,_ in e["b"]]); width=1 if e["unit"]=="C" else 2
    mm=(q*c).sum(); ms=np.sqrt((q*(c-mm)**2).sum()); fav=int(q.argmax()); t,v=G[st]; i=np.searchsorted(t,r.ts,side="right"); j=np.searchsorted(t,meta.t0[ev]); mx=float(value(v[j:i].max(),e["unit"])) if i>j else np.nan; cur=float(value(v[i-1],e["unit"])) if i else np.nan
    f=lambda l:(lambda z:np.nan if z is None else (z[0]*1.8+32 if e["unit"]=="F" else z[0]))(em[l].get((st,r.date)))
    rows.append(dict(city=r.city,date=r.date,h=r.h,ev=ev,mk=r.mk,c=r.c,won=r.won,cost=r.cost,pnl=r.pnl,off=(c[r.mk]-mm)/width,offav=r.mk-fav,mid=q[r.mk],ms=ms/width,togo=(c[r.mk]-mx)/width,f0=(f(0)-mm)/width,f1=(f(1)-mm)/width,win=(e["w"]-fav)))
Q=pd.DataFrame(rows); print(len(Q)); print("range bought, steps from the favourite:"); g=Q.groupby("offav").agg(n=("c","size"),cost=("cost","sum"),pnl=("pnl","sum"),c=("c","mean"),won=("won","mean"),mid=("mid","mean")); g["roi"]=100*g.pnl/g.cost; print(g.round(2).to_string())
print("ranges bought per event:",Q.groupby("ev").mk.nunique().value_counts().to_dict(),"| trades per range",round(len(Q)/len(Q.groupby(["ev","mk"])),2)); print("events a day",round(Q.groupby("date").ev.nunique().mean(),1))
print("off (range - market mean, in ranges) vs forecast - market mean: corr f0 %.2f f1 %.2f"%(Q.off.corr(Q.f0),Q.off.corr(Q.f1)), "| mean off %.2f f0 %.2f f1 %.2f"%(Q.off.mean(),Q.f0.mean(),Q.f1.mean()))
print(Q.groupby(pd.cut(Q.h,[5,6,7,8,9,10,11,12,13])).agg(n=("c","size"),cost=("cost","sum"),pnl=("pnl","sum"),off=("off","mean"),togo=("togo","mean")).round(2).to_string())
y=Q[Q.offav!=0]; print("bought above the favourite:",(Q.offav>0).mean().round(2),"below:",(Q.offav<0).mean().round(2))
Q.to_pickle(f"m_{w}.pkl"); print(Q.sample(25,random_state=1).sort_values("date").round(2).to_string())
