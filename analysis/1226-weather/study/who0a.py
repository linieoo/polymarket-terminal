from base import *
pd.set_option("display.width",250)
T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); T["e"]=(T.won-T.c-.01*T.c*(1-T.c)).astype(float); T["usd"]=(T.c*T["size"]).astype(float); T["r"]=T.e/T.c*T.usd
for w in sys.argv[1:]:
    x=T[(T.wallet==w)&(T.c>.03)&(T.c<.97)].copy(); s=((x.ts%21600)-3600)%21600/3600     # hours since 01, 07, 13, 19 UTC
    g=x.groupby(pd.cut(s,[0,.4,.5,.6,.75,1,1.5,2,3,4,5,6])).agg(n=("e","size"),usd=("usd","sum"),e=("e","mean"),r=("r","sum")); g["roi"]=100*g.r/g.usd; g["e"]*=100; print(w,"hours since 01/07/13/19 UTC"); print(g.round(1).T.to_string())
    k=x.groupby(["ev"]).agg(sides=("bet","nunique"),ranges=("mk","nunique"),yes=("bet","mean"),usd=("usd","sum"),r=("r","sum"),n=("e","size")); print("per market: ranges",k.ranges.describe()[["mean","50%","max"]].round(1).to_dict(),"both kinds of bet in",round((k.sides>1).mean(),2),"| usd a market",round(k.usd.mean()),"| markets up",round((k.r>0).mean(),2),"mean win/loss",round(k.r[k.r>0].mean(),1),round(k.r[k.r<=0].mean(),1),"| markets a day",round(len(k)/x.date.nunique(),1))
    # position of the bets relative to the final result and to each other
    e=k.nlargest(3,"n").index; 
    for q in e[:2]:
        z=x[x.ev==q].sort_values("ts"); print("  example",z.city.iloc[0],z.date.iloc[0],"winner",z.w.iloc[0],[(round(float(a),1),int(b),"Y" if c else "N",round(float(d),2),round(float(u))) for a,b,c,d,u in zip(z.h,z.mk,z.bet,z.c,z.usd)][:26])
