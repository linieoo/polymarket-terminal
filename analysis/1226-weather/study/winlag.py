from base import *
# minutes between the time stamp of the newest report and the buys of the late-day winners
T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); R=pd.read_pickle("reports.pkl"); us={}
for s,g in R.groupby("st"): c=((g.t//60)%60).value_counts(normalize=True); us[s]=set(c[c>.05].index)
R=R[[(t=="METAR") or (t=="?" and (q//60)%60 in us[s]) for s,q,t in zip(R.st,R.t,R.typ)]]; ts={s:np.sort(g.t.values) for s,g in R.groupby("st")}
T["e"]=(T.won-T.c-.01*T.c*(1-T.c)).astype(float); T["usd"]=(T.c*T["size"]).astype(float); T["r"]=T.e/T.c*T.usd
for w in "d1156233fc fa80052a88 8e40e10d9b 6011655c4a f76253274d 1315702440 9fb0c41fcd af5a007b11 b9012e0d9b 501c9ecce9 3137eff3f4 61bcd2d5c3".split():
    x=T[(T.wallet==w)&(T.h>0)&(T.c<.985)&(T.c>.03)].copy(); st=x.city.astype(str).map(CITY); lag=[]
    for s,t in zip(st,x.ts):
        a=ts.get(s); i=np.searchsorted(a,t,side="right")-1 if a is not None else -1; lag.append((t-a[i])/60 if i>=0 else np.nan)
    x["lag"]=lag; x["us"]=x.unit=="F"; k=pd.cut(x.lag,[0,1,2,3,4,5,6,8,10,15,30,61]); g=x.groupby(k,observed=False).agg(n=("e","size"),usd=("usd","sum"),r=("r","sum")); print(w,"n",len(x),"profit $%.0f"%x.r.sum(),"| by minutes since the newest report: "+" ".join(f"{i.right:.0f}:{int(v.n)}({100*v.r/max(v.usd,1):+.0f}%)" for i,v in g.iterrows()),"| US share",round(x.us.mean(),2))
