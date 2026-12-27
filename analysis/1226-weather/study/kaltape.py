"""Kalshi's opinion against real Polymarket trades, short table: by hours, side, edge; leave out airports; pooled with the price or not.  kaltape.py kind FILE [w of Polymarket's price] [stations to leave out]"""
import sys; KIND,FN=sys.argv[1],sys.argv[2]; WP=float(sys.argv[3]) if len(sys.argv)>3 else 0.; OUT=sys.argv[4].split(",") if len(sys.argv)>4 else []; sys.argv=["x"]
from dayeval import *
D=load(FN); D=D[(D.kind==KIND)&~D.st.isin(OUT)].reset_index(drop=True); PM=chances(D); key={(e,h):i for i,(e,h) in enumerate(zip(D.ev.values,D.h.values))}
T=pd.read_pickle("trades.pkl"); T=T[(T.kind==KIND)&T.ev.isin(D.ev.unique())&(T.c>.03)&(T.c<.95)].copy(); t0=meta.t0.reindex(T.ev).values; T["h"]=(T.ts.values-t0)/3600.; T=T[(T.h>=-14)&(T.h<18)].sort_values("ts"); T["row"]=[key.get((e,int(np.floor(h))),-1) for e,h in zip(T.ev,T.h)]; T=T[T.row>=0]
T["c"]=T.c.astype(float); T["won"]=T.won.astype(float); py=PM[T.row.values,T.mk.values]; T["p"]=np.where(T.bet==1,py,1-py)
if WP>0:
    lo=lambda p:np.log(np.clip(p,.004,.996)/(1-np.clip(p,.004,.996))); T["p"]=1/(1+np.exp(-(WP*lo(T.c)+(1-WP)*lo(T.p))))
T["e"]=T.won-T.c-fee(T.c); T["g"]=T.p-T.c-fee(T.c); T["st"]=D.st.values[T.row.values]; T["per"]=pd.cut(pd.to_datetime(T.date),pd.to_datetime(["2026-10-01","2026-11-10","2026-11-28","2026-12-18","2027-01-01"]),right=False,labels=["to 9 Nov","to 27 Nov","to 17 Dec","to 26 Dec"])
def line(x,nm):
    if len(x)<25: return
    q=x.groupby("date").e.sum(); se=np.sqrt((q**2).sum())/len(x); print(f"  {nm:26s} {len(x):5d} bets, paid {x.c.mean():.2f} said {x.p.mean():.2f} won {x.won.mean():.2f} {100*x.e.mean():+5.1f}c (t {x.e.mean()/se:+.1f}) {100*(x.e/x.c).mean():+4.0f}% | "+" ".join(f"{k}: {100*g.e.mean():+.1f}c({len(g)})" for k,g in x.groupby("per",observed=True) if len(g)>8))
if __name__=="__main__":
    print(KIND,FN,"price weight",WP,"without",OUT,"markets",T.ev.nunique())
    for h0,h1 in ((-14,-6),(-6,0),(0,5),(5,9),(9,13),(13,17)):
        for e0 in (.05,.1):
            g=T[(T.h>=h0)&(T.h<h1)&(T.g>=e0)]; 
            for nm,x in (("Yes",g[g.bet==1]),("No",g[g.bet==0])): line(x.drop_duplicates(["ev","mk","bet"]),f"{h0}..{h1} edge {e0}+ {nm}")
