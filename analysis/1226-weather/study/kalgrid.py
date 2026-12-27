"""every US market on a five-minute grid: Kalshi's chances of Polymarket's eleven ranges (its prices of 20 seconds before, moved by the station difference known then, with the reports
seen so far) next to Polymarket's middle prices (history at five-minute marks until 17 Dec, recorded bids and offers since).  kalgrid.py kind -> kalgrid_KIND.npz + .pkl"""
import sys; KIND=sys.argv[1]; NP=float(sys.argv[2]) if len(sys.argv)>2 else 50.; WI=float(sys.argv[3]) if len(sys.argv)>3 else 2.; ZE=float(sys.argv[4]) if len(sys.argv)>4 else .25; sys.argv=["x"]
from kmin import *
import sim2
O=[o for o in load_min(("old","new")) if o.kind==KIND and o.ev>=0 and len(o.t)]; R=pd.read_pickle("reports.pkl"); RG={s:(g.t.values,g.v.values/10.) for s,g in R.sort_values("t").groupby("st")}
Kd=pd.read_pickle("day_kal2.pkl"); off=Kd.drop_duplicates(["st","kind","d"]).set_index(["st","kind","d"])[["off","osd"]]; first=sim2.B.groupby("ev").t.agg(["min","max"]); rows=[]; bids=[]; asks=[]; qs=[]
for o in O:
    if (o.st,o.kind,o.d) not in off.index: continue
    t0,t1=int(meta.t0[o.ev]),int(meta.t1[o.ev]); rec=o.ev in first.index and first["min"][o.ev]<t0
    if not rec and o.d>=dt.date(2026,12,17): continue
    end=min(t0+18*3600,first["max"][o.ev]+300) if rec else dt.datetime(o.d.year,o.d.month,o.d.day,11,56,tzinfo=dt.timezone.utc).timestamp()
    ts=np.arange(max(t0-17*3600,(int(o.t[0])//300+1)*300+1200),end,300).astype("int64")
    if not len(ts): continue
    i=at(o,ts,20); ok=(i>=0)&(ts-o.t[np.maximum(i,0)]<3*3600); of,osd=off.loc[(o.st,o.kind,o.d)]; rt,rv=RG[o.st]; a=np.searchsorted(rt,t0); n=np.searchsorted(rt,ts-240)
    if rec: b,a_,ok2=sim2.quotes(np.full(len(ts),o.ev),ts); b=np.where(ok2,b,np.nan); a_=np.where(ok2,a_,np.nan); q=(b+a_)/2
    else: q=mids(np.full(len(ts),o.ev),ts); b=a_=np.full(q.shape,np.nan)
    c=np.where(LO[o.ev]<=-900,HI[o.ev]-1.,np.where(HI[o.ev]>=900,LO[o.ev]+1.,(LO[o.ev]+HI[o.ev])/2.)); w_=np.where(np.isfinite(q),np.maximum(q-.004,0),0); pm=np.where(w_.sum(1)>.5,(w_*c).sum(1)/np.maximum(w_.sum(1),1e-9),np.nan)+of*1.8
    mu,sd,s=fit_prior(o,o.q[np.maximum(i,0)],pm,(ts-t0)/3600.,NP,WI,ZE) if NP>0 else fit_many(o,o.q[np.maximum(i,0)]); mu[~ok]=np.nan
    M=np.array([np.nan if k<=a else (rv[a:k].max() if KIND=="high" else rv[a:k].min()) for k in n]); X=pd.DataFrame(dict(ev=o.ev,st=o.st,kind=KIND,d=o.d,t=ts,h=(ts-t0)/3600.,mu=(mu-32)/1.8-of,sd=np.sqrt((sd/1.8)**2+osd**2),M=M,sh=0.,fa=1.,rec=rec,kmu=mu,ksd=sd,ksp=np.nansum(np.where(np.isfinite(o.q[np.maximum(i,0)][:,:,1]),o.q[np.maximum(i,0)][:,:,1],1.)-np.nan_to_num(o.q[np.maximum(i,0)][:,:,0]),axis=1),kage=(ts-o.t[np.maximum(i,0)])/60.))
    rows.append(X); bids.append(b); asks.append(a_); qs.append(q)
X=pd.concat(rows,ignore_index=True); b,a,q=map(np.concatenate,(bids,asks,qs)); X["w"]=meta.w.reindex(X.ev).values; good=X.mu.notna().values&X.w.notna().values; X,b,a,q=X[good].reset_index(drop=True),b[good],a[good],q[good]; P=chances(X); X.to_pickle(f"kalgrid_{KIND}.pkl"); np.savez_compressed(f"kalgrid_{KIND}.npz",P=P.astype("f4"),b=b.astype("f4"),a=a.astype("f4"),q=q.astype("f4"))
print(KIND,len(X),"rows",X.ev.nunique(),"markets, recorded",X[X.rec].ev.nunique(),"| all eleven middles known",np.isfinite(q).all(1).mean().round(3),"sum of middles",np.nanpercentile(q.sum(1),[1,10,50,90,99]).round(2))
