from base import *
T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); T["e"]=(T.won-T.c-.01*T.c*(1-T.c)).astype(float); T["usd"]=(T.c*T["size"]).astype(float); T["r"]=T.e/T.c*T.usd
for w in "6cd2a3a016 93dd5294fb a3f0b63cc3 eb1b3ef272".split():
    x=T[T.wallet==w].copy(); x["m"]=(x.ts%3600)/60; q=x[(x.m>=9)&(x.m<25)]; x["wk"]=pd.to_datetime(x.ts,unit="s").dt.to_period("W").astype(str).str[:10]
    print(w,"trades",len(x),"| seconds within minutes 9-25:",{int(a):int(b) for a,b in (q.m.round(0)).value_counts().sort_index().items()})
    print("   by UTC hour:",(x.ts%86400//3600).value_counts().sort_index().to_dict())
    print("   by week:",x.groupby("wk").agg(n=("e","size"),r=("r","sum")).round(0).astype(int).T.to_dict("list"))
    print("   cities:",x.city.nunique(),x.city.value_counts().head(8).to_dict(),"| unit F share",round((x.unit=="F").mean(),2),"| kinds",x.kind.value_counts().to_dict())
