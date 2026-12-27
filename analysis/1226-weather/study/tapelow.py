"""real taker trades with our model's opinion at that moment: does a better forecast earn at prices that really traded?  tapelow.py kind h0 h1 [ours=day_mos.pkl]"""
import sys; KIND,H0,H1=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); FN=sys.argv[4] if len(sys.argv)>4 else "day_mos.pkl"; sys.argv=["x"]
from dayeval import *
D=load(FN); D=D[(D.kind==KIND)&(D.h>=H0)&(D.h<H1)].reset_index(drop=True); PM=chances(D); key={(e,h):i for i,(e,h) in enumerate(zip(D.ev.values,D.h.values))}
T=pd.read_pickle("trades.pkl"); T=T[(T.kind==KIND)&(T.date>=D.d.min())&(T.c>.03)&(T.c<.95)].copy(); t0=meta.t0.reindex(T.ev).values; T["h"]=(T.ts.values-t0)/3600.; T=T[(T.h>=H0)&(T.h<H1)].sort_values("ts"); T["row"]=[key.get((e,int(np.floor(h))),-1) for e,h in zip(T.ev,T.h)]; T=T[T.row>=0]
T["c"]=T.c.astype(float); T["won"]=T.won.astype(float); py=PM[T.row.values,T.mk.values]; T["p"]=np.where(T.bet==1,py,1-py); T["e"]=T.won-T.c-fee(T.c); T["per"]=pd.cut(pd.to_datetime(T.date),pd.to_datetime(["2026-10-01","2026-11-10","2026-11-28","2026-12-18","2027-01-01"]),right=False,labels=["Oct20-Nov9","Nov10-27","Nov28-Dec17","Dec18-26"])
print(KIND,H0,H1,FN,"markets",T.ev.nunique(),"trades",len(T))
def line(x,nm):
    if len(x)<20: print(f"  {nm}: {len(x)}"); return
    q=x.groupby("date").e.sum(); se=np.sqrt((q**2).sum())/len(x); print(f"  {nm:34s} {len(x):5d} bets, {x.ev.nunique():4d} markets, paid {x.c.mean():.2f} ours {x.p.mean():.2f} won {x.won.mean():.2f} {100*x.e.mean():+5.1f}c (t {x.e.mean()/se:+.1f}) {100*(x.e/x.c).mean():+4.0f}% | "+" ".join(f"{k}: {100*g.e.mean():+.1f}c({len(g)})" for k,g in x.groupby("per",observed=True) if len(g)>8))
for e0 in (-1,-.2,-.1,-.05,0,.05,.1,.15,.2):
    x=T[(T.p-T.c-fee(T.c)>=e0)&(T.p-T.c-fee(T.c)<(e0+(.8 if e0==-1 else .1 if e0==-.2 else .05 if e0<.2 else 1)))].drop_duplicates(["ev","mk","bet"]); line(x,f"ours less price {e0:+.2f}.. (first)")
for e0 in (.05,.08,.12): 
    g=T[T.p-T.c-fee(T.c)>=e0]; line(g.drop_duplicates(["ev","mk","bet"]),f"edge {e0}+ all"); line(g[g.bet==1].drop_duplicates(["ev","mk","bet"]),f"edge {e0}+ Yes"); line(g[g.bet==0].drop_duplicates(["ev","mk","bet"]),f"edge {e0}+ No")
# information beyond the price
from scipy.optimize import minimize as mz
lo=lambda p:np.log(np.clip(p,.005,.995)/(1-np.clip(p,.005,.995))); x=T.drop_duplicates(["ev","mk","bet","row"]); 
for k,g in [("all",x)]+list(x.groupby("per",observed=True)):
    if len(g)<100: continue
    X=np.column_stack([np.ones(len(g)),lo(g.c.values),lo(g.p.values)]); y=g.won.values; f=mz(lambda w:np.logaddexp(0,-(2*y-1)*(X@w)).mean(),np.zeros(3),method="BFGS").x; pp=1/(1+np.exp(-X@f)); H=np.linalg.inv((X*(pp*(1-pp))[:,None]).T@X); s=X*(y-pp)[:,None]; G=pd.DataFrame(s).groupby(g.ev.values).sum().values; V=H@(G.T@G)@H; print(f"  weights {k}: price {f[1]:.2f} (t {f[1]/V[1,1]**.5:.1f}), ours {f[2]:.2f} (t {f[2]/V[2,2]**.5:.1f}), {len(g)} trades")
