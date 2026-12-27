"""87 days of real taker trades: bets on the leading range (Yes at 35-80c), one a market and window: what did they earn?  favtape.py kind"""
import sys; KIND=sys.argv[1]
import numpy as np,pandas as pd
T=pd.read_pickle("trades.pkl"); T=T[(T.kind==KIND)&(T.h>=-48)&(T.h<14)].sort_values("ts").reset_index(drop=True); T["c"]=T.c.astype(float); T["won"]=T.won.astype(float); fee=.01
T["py"]=np.where(T.bet==1,T.c,1-T.c); T["month"]=pd.to_datetime(T.date).dt.strftime("%m"); T["half"]=pd.to_datetime(T.date).apply(lambda d:"Oct 1-22" if d<pd.Timestamp(2026,10,23) else "Oct 23-Nov 20" if d<pd.Timestamp(2026,11,21) else "Nov 21-Dec 17" if d<pd.Timestamp(2026,12,18) else "Dec 18-26")
# leading range at each moment: the last price seen of each range; the leader = highest last price
lead=np.zeros(len(T),bool); second=np.zeros(len(T)); lastgap=np.zeros(len(T))
for ev,ix in T.groupby("ev",sort=False).indices.items():
    last={}; mk=T.mk.values[ix]; py=T.py.values[ix]
    for i,m,p in zip(ix,mk,py):
        last[m]=p; o=max((v for k,v in last.items() if k!=m),default=0); lead[i]=p>=o; second[i]=o
T["lead"]=lead; T["o"]=second
def line(x,nm):
    x=x.drop_duplicates("ev"); e=x.won-x.c-fee*x.c*(1-x.c)
    if len(x)<30: return
    q=e.groupby(x.date).sum(); d=q.values; se=np.sqrt((d**2).sum())/len(x); print(f"  {nm:58s} {len(x):5d} markets, paid {x.c.mean():.2f} won {x.won.mean():.2f} {100*e.mean():+5.1f}c (se {100*se:.1f}, t {e.mean()/se:+.1f}) {100*(e/x.c).mean():+4.0f}% | "+" ".join(f"{k}: {100*e[x.half==k].mean():+.1f}c({(x.half==k).sum()})" for k in ("Oct 1-22","Oct 23-Nov 20","Nov 21-Dec 17","Dec 18-26") if (x.half==k).sum()>5))
for h0,h1 in ((-48,-36),(-36,-24),(-24,-12),(-12,-4),(-4,0),(0,4),(4,8),(8,14)):
    g=T[(T.h>=h0)&(T.h<h1)]; print(KIND,h0,h1)
    for p0,p1 in ((.35,.5),(.5,.7),(.7,.9),(.35,.8)): line(g[(g.bet==1)&g.lead&(g.c>=p0)&(g.c<p1)],f"bets ON the leader at {p0}-{p1}")
    line(g[(g.bet==0)&g.lead&(g.py>=.35)&(g.py<.8)],"bets AGAINST the leader (No at 20-65c)")
    line(g[(g.bet==1)&~g.lead&(g.c>=.1)&(g.c<.35)],"bets ON a follower at 10-35c")
    line(g[(g.bet==0)&~g.lead&(g.py>=.1)&(g.py<.35)],"bets AGAINST a follower (No at 65-90c)")
    line(g[(g.bet==1)&(g.c>=.02)&(g.c<.1)],"bets ON an outsider at 2-10c")
    line(g[(g.bet==0)&(g.py>=.02)&(g.py<.1)],"bets AGAINST an outsider (No at 90-98c)")
