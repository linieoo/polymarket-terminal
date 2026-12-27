"""outsiders ("moonshots") at 1-12c on real trades: which kind comes in more often than paid for?  moon.py kind"""
import sys; KIND=sys.argv[1]; sys.argv=["x"]
from dayeval import *
T=pd.read_pickle("trades.pkl"); T=T[(T.kind==KIND)&(T.h>=-36)&(T.h<23)&(T.bet==1)&(T.c>=.008)&(T.c<=.12)].copy(); T["c"]=T.c.astype(float); T["won"]=T.won.astype(float)
S=pd.read_pickle("trades.pkl"); S=S[(S.kind==KIND)&(S.h>=-36)&(S.h<23)&(S.bet==0)&(S.c>=.88)&(S.c<=.992)].copy(); S["won"]=1-S.won.astype(float); S["c"]=1-S.c.astype(float)   # sold: Yes price received, did it come in
# where is the range: above or below the leading range at that time (last prices)
A=pd.read_pickle("trades.pkl"); A=A[(A.kind==KIND)].sort_values("ts"); A["py"]=np.where(A.bet==1,A.c,1-A.c); top={}
for ev,g in A.groupby("ev"): top[ev]=(g.ts.values,g.mk.values,g.py.values)
def leader(ev,ts):
    t,m,p=top[ev]; k=np.searchsorted(t,ts); last={}
    for i in range(max(0,k-400),k): last[m[i]]=p[i]
    return max(last,key=last.get) if last else -1
def side(X):
    X=X.sort_values("ts").drop_duplicates(["ev","mk","hb"]).copy(); X["L"]=[leader(e,t) for e,t in zip(X.ev,X.ts)]; X["pos"]=np.where(X.mk<X.L,"colder",np.where(X.mk>X.L,"warmer","-")); return X
for X in (T,S): X["hb"]=pd.cut(X.h,[-36,-24,-12,0,4,8,12,16,23],right=False).astype(str); X["cb"]=pd.cut(X.c,[0,.025,.06,.121]).astype(str)
def tab(X,nm,sgn):
    X=side(X); X["e"]=sgn*(X.won-X.c)-fee(X.c)
    print(KIND,nm); 
    for (h,p),g in X.groupby(["hb","pos"],sort=False):
        if len(g)<80 or p=="-": continue
        q=g.groupby("date").e.sum(); se=np.sqrt((q**2).sum())/len(g); mo=g.groupby(pd.to_datetime(g.date).dt.month).apply(lambda z:f"{100*z.e.mean():+.1f}c({len(z)})"); print(f"  {h:12s} {p}: {len(g):5d} ranges, price {100*g.c.mean():.1f}c came in {100*g.won.mean():.1f}% -> {100*g.e.mean():+.2f}c (t {g.e.mean()/se:+.1f}) = {100*(g.e/g.c).mean():+.0f}% | "+" ".join(f"{k}: {v}" for k,v in mo.items())+" | by price "+" ".join(f"{k}: {100*z.c.mean():.1f}->{100*z.won.mean():.1f}%({len(z)})" for k,z in g.groupby("cb")))
tab(T,"BOUGHT (Yes, takers)",1); tab(S,"SOLD (Yes sold or No bought by takers; result for the seller)",-1)
