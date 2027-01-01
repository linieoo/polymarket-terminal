import gzip,json,collections,numpy as np,pandas as pd
P=pd.read_pickle("out/pos.pkl"); B=pd.read_pickle("out/buys.pkl"); R,O=pd.read_pickle("out/runs.pkl")
ny=lambda ms:(pd.Timestamp(ms,unit="ms")-pd.Timedelta(hours=5)).strftime("%d %H:%M")
f=P[(P.svc=="fast")&P.open]; print("FAST, open when a run stopped:\n",f[["run","bot","slug","cost"]].to_string() if len(f) else "none")
S=1798758350000
print("\nf3s in the new run",P[(P.bot=="f3s")&(P.run=="20270101-184121")][["slug","sh","cost","win","pnl"]].to_string())
g=P[(P.svc=="fast")&P.bot.str.match("^(g|f|c|a)")&~P.open]
T=g.groupby("bot").agg(windows=("slug","nunique"),stake=("cost","sum"),pnl=("pnl","sum"),won=("pnl",lambda v:round(100*(v>0).mean())),worst=("pnl","min")); print("\nfast 5/15 min bots since 30 Dec 7:06 AM\n",T.round(0).to_string())
a=g[(g.bot=="g8b")&(g.run>="20261231-10")].set_index("slug"); b=g[g.bot=="g12"].set_index("slug")
print("\ng8b",len(a),"windows",round(a.pnl.sum()),"| g12",len(b),round(b.pnl.sum()))
j=a[["pnl","cost","sh"]].join(b[["pnl","cost","sh"]],rsuffix="12",how="outer"); both=j.dropna(); print("both:",len(both),round(both.pnl.sum()),round(both.pnl12.sum()),"| only g8b:",len(j[j.pnl12.isna()]),round(j[j.pnl12.isna()].pnl.sum()),"lost",(j[j.pnl12.isna()].pnl<0).sum(),"| only g12:",len(j[j.pnl.isna()]),round(j[j.pnl.isna()].pnl12.sum()))
print("g8b worst:",a.pnl.nsmallest(5).round(0).to_dict()); print("g12 worst:",b.pnl.nsmallest(5).round(0).to_dict())
v=P[(P.svc=="slow")&P.bot.isin(["v36","v38","v8w","v8l","v12b","v14","v4b","v39"])]
for nm,t in (("since 30 Dec 7:06 AM",1798632351000),("since 31 Dec 6:05 PM",S)):
    q=v[(v.t0>=t)&~v.open]; print("\nslow",nm); 
    for x,z in q.groupby("bot"):
        e=z.groupby(z.slug.str.rsplit("-",n=1).str[1] if x in("v36","v38") else z.end).pnl.sum(); print(f"  {x}: {len(z)} bets, {len(e)} separate ends, won {100*(z.pnl>0).mean():.0f}%, stake ${z.cost.sum():.0f}, result {z.pnl.sum():+.0f} (t {e.sum()/(e.std()*len(e)**.5) if len(e)>2 else 0:+.1f}), best end {e.max():+.0f} worst {e.min():+.0f}")
q=v[v.bot.isin(["v36","v38"])&(v.t0>=1798632351000)&~v.open].copy(); q["len"]=q.slug.str.extract(r"updown-(\w+)-")[0]; q["c"]=q.slug.str.split("-").str[0]; print(q.pivot_table(index=["bot","len","c"],values=["pnl","cost"],aggfunc=["sum","count"]).round(0).to_string())
for s in ("far","slow"):
    for x in (("v26",) if s=="far" else ("v8w",)):
        o=[y for y in O[s][x]]; a0=[y for y in o if y[0]<S][-1]; a1=[y for y in o if y[0]<1798778300000 or True][-1]; print(x,"own",round(a0[1]+a0[2],1),"at 31 Dec 6:05 PM ->",round(a1[1]+a1[2],1),"at",ny(a1[0]))
