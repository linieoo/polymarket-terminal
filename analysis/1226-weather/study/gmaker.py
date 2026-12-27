"""resting orders under Google's fair price (mixed with the market's own, weights of earlier days): filled only when a real taker paid at least a cent more than ours would have cost him.  gmaker.py gv_X.pkl [seconds between view and trade]"""
from gtape import *
D,PM,Q,q,P,W,T0=tape(ARG[1],int(ARG[2]) if len(ARG)>2 else 120); T=T0[T0.p.notna()].copy(); fair=1-T.p.values; px=1-T.c.values; won=1-T.won.values
b0=pd.DataFrame(dict(ev=T.ev.values,mk=T.mk.values,bet=1-T.bet.values,h=T.h.values,fair=fair,px=px,won=won,size=T["size"].values.astype(float),date=T.date.values,kind=T.kind.values,mid=1-T.mid.values,wallet=T.wallet.astype(str).values))
def show(x,nm):
    if len(x)<40: return
    dd=x.groupby("date").pnl.sum(); per=" ".join(f"{n}: {100*y.pnl.sum()/max(y.usd.sum(),1):+.1f}%(${y.pnl.sum():+.0f})" for n,a,b in PER for y in [x[(x.date>=a)&(x.date<b)]]); print(f"{nm}: {len(x)} fills, {x.ev.nunique()} markets, ${x.usd.sum():.0f} at {x.usd.sum()/x.sh.sum():.2f} won {(x.won*x.sh).sum()/x.sh.sum():.2f}, {100*x.pnl.sum()/x.sh.sum():+.1f}c, {100*x.pnl.sum()/x.usd.sum():+.1f}% = ${x.pnl.sum()/dd.size:+.0f} a day (t {dd.sum()/np.sqrt((dd**2).sum()):.1f}, up {(dd>0).sum()}/{dd.size}) | {per}")
for kind in ("lowe","high"):
    for h0,h1 in ((-36,-24),(-24,-12),(-12,0),(0,6),(6,12),(12,20)):
        for bet,nm in ((1,"Yes"),(0,"No")):
            for m in (.02,.04,.07,.1):
                x=b0[(b0.kind==kind)&(b0.h>=h0)&(b0.h<h1)&(b0.bet==bet)]; b=np.floor((x.fair-m)*100+1e-9)/100; g=(b>=.03)&(b<=.95)&(x.px<b-.0051); x=x[g].assign(b=b[g]); x["sh"]=np.minimum(x["size"],20/x.b); x["usd"]=x.sh*x.b; x["cum"]=x.groupby(["ev","mk"]).usd.cumsum(); x=x[x.cum<=25]; x["pnl"]=x.sh*(x.won-x.b); show(x,f"{kind} {h0}..{h1} {nm} {100*m:.0f}c under fair")
