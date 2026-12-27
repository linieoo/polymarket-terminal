"""real trades against our chances: a taker's trade shows an offer; would we have wanted it?  gtape.py NAME MODE"""
from gbook import *
name,mode=ARG[1:3]
D,PM,Q,q=build(name,mode); P,W=pooled(D,PM,Q); print(score(D,PM,Q,P).to_string()); 
for k in ("high","lowe"): print(k,"weights ours/market, last fit:",{f"{HC[c]}..{HC[c+1]}":x.round(2).tolist() for (kk,c,s),x in W.items() if kk==k and s==max(s2 for (k2,c2,s2) in W if k2==k and c2==c)})
T=pd.read_pickle("trades.pkl"); T=T[(T.buy==1)&(T.c>.02)&(T.c<.97)&(T.date>=D.d.min())]; key=pd.Series(np.arange(len(D)),index=D.ev.values.astype("int64")*1000+D.q.values+200); LATE=60
T=T.assign(q=np.floor((T.ts-LATE-T.t0)/900)).copy(); T=T[(T.q>=-144)&(T.q<92)]; T["row"]=key.reindex(T.ev.values.astype("int64")*1000+T.q.values.astype("int64")+200).values; T=T[T.row.notna()]; T["row"]=T.row.astype(int); yes=T.bet.values==1; r,m=T.row.values,T.mk.values
for nm,A in (("p",P),("own",PM),("mid",Q)): x=A[r,m].astype(float); T[nm]=np.where(yes,x,1-x)
T["c"]=T.c.astype(float); T["e"]=T.won-T.c-fee(T.c); T["g"]=T.p-T.c-fee(T.c); T["age"]=D.age.values[r]; T["h"]=(T.ts-T.t0)/3600.; T=T.sort_values("ts"); T.to_pickle(f"gtape_{name}_{mode}.pkl")
def line(x,nm):
    if len(x)<15: return print(f"  {nm:34s} only {len(x)}")
    z=x.groupby("date").e.sum(); se=np.sqrt((z**2).sum())/len(x); half=sorted(x.date.unique())[x.date.nunique()//2]; a,b=(x[x.date<half],x[x.date>=half]); u=20*x.e/x.c; print(f"  {nm:34s} {len(x):5d} bets, paid {x.c.mean():.2f} said {x.p.mean():.2f} won {x.won.mean():.2f} {100*x.e.mean():+5.1f}c (t {x.e.mean()/se:+.1f}) {100*(x.e/x.c).mean():+4.0f}% ${u.sum():+6.0f} at $20 | halves {100*a.e.mean():+.1f}c {100*b.e.mean():+.1f}c | days up {(z>0).sum()}/{len(z)}")
if __name__=="__main__":
    print("trades",len(T),"with our chance",T.p.notna().sum())
    for kind in ("high","lowe"):
        for h0,h1 in ((-36,-24),(-24,-12),(-12,0),(0,6),(6,9),(9,12),(12,15),(15,23)):
            g=T[(T.kind==kind)&(T.h>=h0)&(T.h<h1)]
            for e in (.03,.06,.1):
                for nm,b in (("Yes",1),("No",0)): line(g[(g.bet==b)&(g.g>=e)].drop_duplicates(["ev","mk"]),f"{kind} {h0}..{h1} edge {e} {nm}")
