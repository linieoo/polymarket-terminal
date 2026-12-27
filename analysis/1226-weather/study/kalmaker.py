"""resting orders priced off Kalshi: at every moment a bid for Yes and one for No in each range, d under the fair price (Polymarket's middle and Kalshi's chance of 30 seconds before the trade,
half and half or with the fresh moves only); filled when a real taker paid a price at least a cent worse for him than ours would have been.  No fee.  kalmaker.py kind w [stations out]"""
import sys; A_=sys.argv; KIND,W_=A_[1],A_[2]; OUT_=A_[3] if len(A_)>3 else "KLGA,KORD,KDAL"
sys.argv=["x",KIND,W_,OUT_]; exec(open("kaltape2.py").read().split('def line(')[0].replace('sys.argv=["x"]',"sys.argv=['x']"))
T["price"]=T.c; T["usd_"]=T.c*0
sz=T["size"].values if "size" in T else T["n"].values
print(KIND,"weight of the middle",W_,"trades",len(T),"markets",T.ev.nunique(),"columns",[c for c in T.columns][:18])
def show(x,nm):
    if len(x)<30: return
    e=100*x.pnl; z=(x.pnl*x.sh).groupby(x.date).sum(); se=np.sqrt((z**2).sum()); print(f"  {nm:26s} fills {len(x):6d} in {x.groupby(['ev','mk']).ngroups:5d} ranges, paid {x.bid.mean():.2f} won {(1-x.won).mean():.2f} {e.mean():+5.1f}c a fill, by shares {100*(x.pnl*x.sh).sum()/x.sh.sum():+5.1f}c, ${z.sum():+8.0f} (t {z.sum()/se:+.1f}), days up {(z>0).sum()}/{len(z)} | "+" ".join(f"{k}: {100*(g.pnl*g.sh).sum()/g.sh.sum():+.1f}c ${(g.pnl*g.sh).sum():+.0f}" for k,g in x.groupby("per",observed=True)))
for h0,h1 in ((-14,-6),(-6,0),(0,5),(5,9),(9,13),(13,17),(-14,13)):
    print(f"hours {h0}..{h1}")
    for d in (.01,.02,.03,.05,.08):
        g=T[(T.h>=h0)&(T.h<h1)&(T.p<=T.c-d-.01)].copy(); g["bid"]=np.floor((1-g.p-d)*100)/100; g=g[(g.bid>.02)&(g.bid<.97)]; g["pnl"]=(1-g.won)-g.bid; g["sh"]=np.minimum(sz[g.index.map(lambda i:i)] if False else g["size"],20/g.bid)
        # at most five fills a range and side
        g=g[g.groupby(["ev","mk","bet"]).cumcount()<5]; show(g,f"{100*d:.0f}c under fair")
