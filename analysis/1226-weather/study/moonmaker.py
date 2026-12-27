"""resting bids for outsiders: what did those who bought from selling takers earn, with $5 a fill and $10 a range, paying one tick more to be first?  moonmaker.py kind"""
import sys; KIND=sys.argv[1]; sys.argv=["x"]
from dayeval import *
A=pd.read_pickle("trades.pkl"); A=A[(A.kind==KIND)].sort_values("ts"); A["py"]=np.where(A.bet==1,A.c,1-A.c).astype(float); top={}
for ev,g in A.groupby("ev"): top[ev]=(g.ts.values,g.mk.values,g.py.values)
def leader(ev,ts):
    t,m,p=top[ev]; k=np.searchsorted(t,ts); last={}
    for i in range(max(0,k-300),k): last[m[i]]=p[i]
    return max(last,key=last.get) if last else -1
S=A[(A.h>=-36)&(A.h<23)&(A.bet==0)&(A.py>=.004)&(A.py<=.20)].copy(); S["won"]=1-S.won.astype(float); S["L"]=[leader(e,t) for e,t in zip(S.ev,S.ts)]; S["pos"]=np.where(S.mk<S.L,"colder",np.where(S.mk>S.L,"warmer","-")); S=S[S.pos!="-"]
S["hb"]=pd.cut(S.h,[-36,-12,0,4,8,12,16,23],right=False).astype(str); S["cb"]=pd.cut(S.py,[0,.0151,.031,.061,.121,.21]).astype(str); S["b"]=np.where(S.py<.04,S.py+.001,S.py+.01); S["sh"]=np.minimum(S["size"].astype(float),5/S.b); S["usd"]=S.sh*S.b; S["cum"]=S.groupby(["ev","mk","hb"]).usd.cumsum(); S=S[S.cum<=12]; S["pnl"]=S.sh*(S.won-S.b); S["m"]=pd.to_datetime(S.date).dt.month; nd=S.date.nunique()
S.to_pickle(f"moonmaker_{KIND}.pkl")
for (h,p),g in S.groupby(["hb","pos"]):
    out=[]
    for k,z in [("all",g)]+list(g.groupby("cb")):
        if len(z)<60: continue
        q=z.groupby("date").pnl.sum(); t=q.sum()/np.sqrt((q**2).sum()); out.append(f"    {k:15s} {len(z):5d} fills {z.groupby(['ev','mk']).ngroups:5d} ranges ${z.usd.sum():6.0f} at {100*z.usd.sum()/z.sh.sum():.1f}c, came in {100*(z.won*z.sh).sum()/z.sh.sum():.1f}% -> {100*z.pnl.sum()/z.usd.sum():+.0f}% = ${z.pnl.sum()/nd:+.2f} a day (t {t:+.1f}) | "+" ".join(f"{m}: {100*y.pnl.sum()/y.usd.sum():+.0f}%" for m,y in z.groupby("m")))
    if out: print(KIND,h,p); print("\n".join(out))
