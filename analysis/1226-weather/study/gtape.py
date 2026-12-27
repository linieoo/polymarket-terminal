"""real trades against our chances: a taker's trade shows an offer; would we have wanted it?  gtape.py gv_X.pkl [seconds between our view and the trade]"""
from gbook import *
def tape(src,late=30):
    D,PM,Q,q=build(src); P,W=pooled(D,PM,Q); step=D.attrs["step"]; T=pd.read_pickle("trades.pkl"); T=T[(T.buy==1)&(T.c>.02)&(T.c<.97)&(T.date>=D.d.min())]; key=pd.Series(np.arange(len(D)),index=D.ev.values.astype("int64")*10000+D.q.values)
    k=np.floor((T.ts.values-late-T.t0.values+36*3600)/(step*60)).astype("int64"); T=T[(k>=0)&(k<59*60//step)].copy(); k=k[(k>=0)&(k<59*60//step)]; r=key.reindex(T.ev.values.astype("int64")*10000+k).values; g=np.isfinite(r); T=T[g].copy(); r=r[g].astype(int); m=T.mk.values; yes=T.bet.values==1
    for nm,A in (("p",P),("own",PM),("mid",Q)): x=A[r,m].astype(float); T[nm]=np.where(yes,x,1-x)
    T["c"]=T.c.astype(float); T["won"]=T.won.astype(float); T["e"]=T.won-T.c-fee(T.c); T["g"]=T.p-T.c-fee(T.c); T["age"]=D.age.values[r]; T["since"]=D.since.values[r]; T["h"]=(T.ts-T.t0)/3600.; T["row"]=r; return D,PM,Q,q,P,W,T.sort_values("ts")
def line(x,nm,usd=20):
    if len(x)<15: return print(f"  {nm:36s} only {len(x)}")
    z=x.groupby("date").e.sum(); se=np.sqrt((z**2).sum())/len(x); u=usd*x.e/x.c; per=" ".join(f"{n}: {100*x.e[(x.date>=a)&(x.date<b)].mean():+.1f}c({((x.date>=a)&(x.date<b)).sum()})" for n,a,b in PER); print(f"  {nm:36s} {len(x):5d} bets, paid {x.c.mean():.2f} said {x.p.mean():.2f} won {x.won.mean():.2f} {100*x.e.mean():+5.1f}c (t {x.e.mean()/se:+.1f}) {100*(x.e/x.c).mean():+4.0f}% ${u.sum():+6.0f} | {per} | days up {(z>0).sum()}/{len(z)}")
if __name__=="__main__":
    D,PM,Q,q,P,W,T=tape(ARG[1],int(ARG[2]) if len(ARG)>2 else 30); print(score(D,PM,Q,P).to_string())
    for k in ("high","lowe"): print(k,"weights ours/market, last fit:",{f"{HC[c]}..{HC[c+1]}":x.round(2).tolist() for (kk,c,s),x in W.items() if kk==k and s==max(s2 for (k2,c2,s2) in W if k2==k and c2==c)})
    print("trades",len(T),"with our chance",T.p.notna().sum())
    for kind in ("high","lowe"):
        for h0,h1 in ((-36,-24),(-24,-12),(-12,0),(0,6),(6,9),(9,12),(12,15),(15,23)):
            g=T[(T.kind==kind)&(T.h>=h0)&(T.h<h1)]
            for e in (.03,.06,.1):
                for nm,b in (("Yes",1),("No",0)): line(g[(g.bet==b)&(g.g>=e)].drop_duplicates(["ev","mk"]),f"{kind} {h0}..{h1} edge {e} {nm}")
