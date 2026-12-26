from base import *
T=pd.read_pickle("trades.pkl"); T=T[(T.c>.04)&(T.c<.96)]; T["e"]=(T.won-T.c-.01*T.c*(1-T.c)).astype(float); T["usd"]=(T.c*T["size"]).astype(float).clip(upper=100); T["r"]=T.e/T.c*T.usd; T["tod"]=(T.ts%86400)//600
for kd,a,b in (("high",-60,0),("high",0,10),("lowe",-60,0)):
    x=T[(T.kind==kd)&(T.h>=a)&(T.h<b)]; g=x.groupby("tod").agg(n=("e","size"),e=("e","mean"),usd=("usd","sum"),r=("r","sum")); g["roi"]=100*g.r/g.usd; g["e"]*=100
    print(f"\n{kd} {a}..{b}: all {len(x)} trades {100*x.e.mean():+.2f}c, {100*x.r.sum()/x.usd.sum():+.1f}% of the money"); 
    k=g.groupby(g.index//6).agg(n=("n","sum"),usd=("usd","sum"),r=("r","sum")); print(" by hour UTC: "+" ".join(f"{i:02d}h:{100*q.r/q.usd:+.1f}%({q.n/1000:.0f}k)" for i,q in k.iterrows()))
    q=g[g.n>len(x)/400]; print(" best 10-minute slots: "+" ".join(f"{i//6:02d}:{i%6}0 {v.roi:+.1f}% n{int(v.n)}" for i,v in q.nlargest(14,"roi").sort_index().iterrows()))
    for lo in (6,12,18,0): print("  around the release",[f"{(i//6)%24:02d}:{i%6}0 {g.roi.get(i,np.nan):+.1f}% ({int(g.n.get(i,0))})" for i in range(lo*6+3,lo*6+15)])
