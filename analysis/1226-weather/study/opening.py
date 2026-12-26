from base import *
T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); T["e"]=(T.won-T.c-.01*T.c*(1-T.c)).astype(float); T["usd"]=(T.c*T["size"]).astype(float); T["r"]=T.e/T.c*T.usd
E=events(); S={e["i"]:dt.datetime.fromisoformat(e["start"].replace("Z","+00:00")).timestamp() for e in E if e["start"]}
T["since"]=(T.ts-T.ev.map(S))/60; first=T.groupby("ev").ts.min(); T["sf"]=(T.ts-T.ev.map(first))/60
print("start time of day (UTC hour) of events:",collections.Counter(int(s%86400//3600) for s in S.values()).most_common(8)); print("first trade after the listed start, minutes:",((first-pd.Series(S).reindex(first.index))/60).describe().round(0).to_dict())
x=T[(T.c>.03)&(T.c<.97)]
for kd in ("high","lowe"):
    g=x[x.kind==kd].groupby(pd.cut(x[x.kind==kd].sf,[-1,1,3,10,30,60,120,240,480,1440])).agg(n=("e","size"),usd=("usd","sum"),r=("r","sum"),e=("e","mean")); g["roi"]=100*g.r/g.usd; g["e"]*=100; print(kd,"by minutes since the first trade:\n",g.round(1).T.to_string())
o=x[(x.sf<30)]; print("who trades in the first half hour (top by profit):"); w=o.groupby("wallet").agg(n=("e","size"),ev=("ev","nunique"),usd=("usd","sum"),r=("r","sum"),e=("e","mean"),yes=("bet","mean"),c=("c","mean")); print(w.sort_values("r",ascending=False).head(15).round(2).to_string())
o2=x[(x.sf<60)]; o2=o2.assign(what=np.where(o2.bet==1,"Yes","No"),b=pd.cut(o2.c,[.03,.1,.25,.5,.75,.97]),half=np.where(o2.date<dt.date(2026,11,14),0,1)); g=o2.groupby(["kind","what","b","half"],observed=True).agg(n=("e","size"),e=("e","mean"),usd=("usd","sum"),r=("r","sum")); g["roi"]=100*g.r/g.usd; g["e"]*=100; print(g.round(1).unstack("half").to_string())
