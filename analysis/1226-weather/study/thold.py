"""thermometers in the view: old guess (pt2), new guess (pt3), next to the public view and to reports known early without error; tape prices, by region and period"""
import sys; AV=sys.argv[1:]; sys.argv=["x"]
src=open("oldby.py").read(); a=src.index('B={"early"'); exec(src[:a])
V={"public":P0,**{f"thermometer {f}":np.where(np.isfinite(x),x,P0) for f,x in ((f,pd.read_pickle(f"therm/{f}.pkl")) for f in AV)},"no error":PE}; have=np.isfinite(pd.read_pickle(f"therm/{AV[-1]}.pkl")).all(1); sts=np.unique(D.st.values[have]); us=np.array([s[0]=="K" for s in D.st.values]); w=D.w.values
for u in (True,False):
    sel=hi&(us==u)&np.isin(D.st.values,sts)
    for p,(x,y) in {"old":(dt.date(2026,11,12),CUT),"new":(CUT,dt.date(2026,12,27))}.items():
        z=sel&(D.d.values>=x)&(D.d.values<y); nd=(y-x).days; print("==","US" if u else "others",p,"airports",len(np.unique(D.st.values[z])),f"rows with a reading {have[z].mean():.2f}")
        base=None
        for nm,A in V.items():
            F=fair(A); r=np.arange(z.sum()); l=np.log(np.maximum(F[z][r,w[z]],1e-4)); m=pd.Series(1000*(l-np.log(np.maximum(Q[z][r,w[z]],1e-4)))).groupby(D.di.values[z]).mean(); base=m if base is None else base; e=m-base; o=[f"{nm:18s} gain over the price {m.mean():+5.1f}, over the public view {e.mean():+5.1f} (t {e.mean()/max(e.std(),1e-9)*len(e)**.5:+.1f})"]
            for c in (.05,.08,.12):
                g=tape(D,F,z,c); q=g.groupby("d").pnl.sum().reindex(pd.date_range(x,y-dt.timedelta(1)).date).fillna(0); o.append(f"{100*c:.0f}c: {len(g)/nd:.0f} a day {100*g.pnl.sum()/g.usd.sum():+.0f}% ${q.mean():+.0f} (t {q.mean()/q.std()*nd**.5:+.1f})")
            print("  "," | ".join(o))
