from base import *
T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); T["e"]=(T.won-T.c-.01*T.c*(1-T.c)).astype(float); T["usd"]=(T.c*T["size"]).astype(float); T["r"]=T.e/T.c*T.usd
W=sys.argv[1:] or "0a0c42f6b1 eb1b3ef272 65f7226a82 6cd2a3a016 93dd5294fb 7cb284668a ce0b1054a2 501c9ecce9 001cb0a0b0 6cc3b9f425 3137eff3f4 a3f0b63cc3 fa80052a88 d1156233fc 61bcd2d5c3 8e40e10d9b".split()
for w in W:
    x=T[(T.wallet==w)&(T.c>.03)&(T.c<.97)]
    if len(x)<40: print(w,"few",len(x)); continue
    m=((x.ts%3600)//300).value_counts(normalize=True).reindex(range(12)).fillna(0)*100; 
    # position in the six-hour cycle, 20-minute steps, main = 01,07,13,19 UTC + minutes
    s=((x.ts-3600)%21600)//1200; k=x.groupby(s).agg(n=("e","size"),usd=("usd","sum"),r=("r","sum")).reindex(range(18)).fillna(0)
    print(f"{w} {x.date.min()}..{x.date.max()} n {len(x)} ROI {100*x.r.sum()/x.usd.sum():+.1f}% | minute of the hour (5-minute steps, %): "+" ".join(f"{int(v):d}" for v in m)); print("     share of trades by 20 minutes after 01/07/13/19 UTC: "+" ".join(f"{100*v/len(x):.0f}" for v in k.n)+"  | ROI: "+" ".join(f"{100*a/b:+.0f}" if b>200 else "." for a,b in zip(k.r,k.usd)))
