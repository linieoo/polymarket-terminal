"""the rule under stress: No on highs from the day before, Yes from midnight on, both only when cheap enough.  Other limits, later buys, wider spreads, fixed weights"""
from gbook import *
import greal, gquote
from g3f import L,soft
from g3bets import fair
CUT=dt.date(2026,12,17)
def rule(D,P,q,en,ey,late=1,latb=60,extra=0.,hn=(-24,13),hy=(0,13),cy=.5,usd=20,event=60,A=None,B=None):
    A=greal.bets(D,P,q,late,extra) if A is None else A; A=A[A.date<CUT].assign(t="assumed"); B=(gquote.bets(D,P,latb) if B is None else B).assign(t="books"); T=pd.concat([A,B],ignore_index=True); T=T[(T.kind=="high")&(((T.bet==0)&(T.h>=hn[0])&(T.h<hn[1])&(T.g>=en))|((T.bet==1)&(T.h>=hy[0])&(T.h<hy[1])&(T.g>=ey)&(T.c<=cy)))]
    g=T.sort_values("h",kind="stable").drop_duplicates(["t","ev","mk","bet"]).copy(); g["usd"]=np.maximum(usd,5*g.c); g["cum"]=g.groupby(["t","ev"]).usd.cumsum(); g=g[g.cum<=event+1e-6]; g["pnl"]=g.usd/g.c*g.e; return g
def say(g,nm):
    out=[]
    for t in ("assumed","books"):
        x=g[g.t==t]; d=x.groupby("date").pnl.sum().reindex(pd.date_range(x.date.min(),x.date.max()).date).fillna(0); y=x[x.bet==1]; n=x[x.bet==0]; out.append(f"{t} {len(x)/len(d):4.1f}/day {100*x.pnl.sum()/x.usd.sum():+5.1f}% ${d.mean():+4.0f}/day (t {d.mean()/d.std()*len(d)**.5:+.1f}, up {(d>0).sum()}/{len(d)}) No {100*n.e.mean():+.1f}c Yes {100*y.e.mean():+.1f}c")
    print(f"{nm:34s} "+" | ".join(out))
if __name__=="__main__":
    D,PM,Q,q,P,W=fair("gv_ga.pkl","gv_go.pkl",3); A=greal.bets(D,P,q,1); B=gquote.bets(D,P,60)
    for e in (.03,.04,.05,.06,.07,.08,.10): say(rule(D,P,q,e,e,A=A,B=B),f"edge from {100*e:.0f}c")
    for hn,hy in (((-36,13),(-36,13)),((-24,13),(-24,13)),((-36,13),(0,13)),((-12,13),(0,13)),((0,13),(0,13)),((-24,0),(0,0.01)),((-24,11),(0,11)),((-24,15),(0,15))): say(rule(D,P,q,.06,.06,hn=hn,hy=hy,A=A,B=B),f"No {hn[0]}..{hn[1]}, Yes {hy[0]}..{hy[1]} h")
    for k,s in ((2,1800),(4,3600)): say(rule(D,P,q,.06,.06,late=k,latb=s),f"bought {s//60} minutes later")
    for x in (.01,.02): say(rule(D,P,q,.06,.06,extra=x,B=B),f"assumed spread {200*x:.0f}c wider")
    D2,PO,_,_=build("gv_go.pkl"); key=lambda d:d.ev.values.astype("int64")*10000+d.q.values; k2=pd.Series(np.arange(len(D2)),index=key(D2)).reindex(key(D)).values; ok=np.isfinite(k2)&np.isfinite(Q).all(1)&(D.qs.values<1.3)&(D.qs.values>.8); po=np.full(PM.shape,np.nan,"float32"); po[ok]=PO[k2[ok].astype(int)]
    for x in ((.34,1.,-.17),(.25,1.,-.1),(.45,1.,-.3),(.2,1.,0),(.3,.95,0),(0.3,1.,-.3)): Pf=np.where(ok[:,None],soft([L(PM),L(np.clip(np.nan_to_num(Q,nan=1e-4),1e-4,1)),L(np.nan_to_num(po,nan=1e-4))],x),np.nan); say(rule(D,Pf,q,.06,.06),f"fixed weights {x}")
