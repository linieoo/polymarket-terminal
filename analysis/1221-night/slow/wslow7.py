"""Checks of the wallet signal: raw results (no hedge in the measure), rating by raw results, walk-forward ratings"""
import numpy as np, pandas as pd, sys, io, contextlib
with contextlib.redirect_stdout(io.StringIO()): import wslow6 as z
import wslow5 as w; A=w.A; fit=z.fit
def reg(P,yc,cols=("edge","G","B"),fe=None):
    X=pd.DataFrame(dict(edge=100*P.edge,G=P.G,B=P.B,q=P.q,q2=P.q**2,ll=np.log(P.lefth),betw=(P.kind=="between")*1.,eth=(P.coin=="eth")*1.),index=P.index); y=100*P[yc]; g=P["T"].astype(str)+P.sd2.astype(str)+(P.lefth//24).astype(str) if fe is None else fe; m=fit(y-y.groupby(g).transform("mean"),X-X.groupby(g).transform("mean"),P["T"].values); return {c:f"{m.params[c]:+.2f} (t {m.tvalues[c]:+.1f})" for c in cols}
k=w.base&(A.q>=.5)&(A.edge>-.05); P=A[k].drop_duplicates(["market","sd2","b6"])
print("hedged:",reg(P,"hret")); print("raw:   ",reg(P,"ret")); P5=A[w.base&(A.q>=.05)&(A.edge>-.05)&(A.edge<.05)].drop_duplicates(["market","sd2","b6"]); print("raw, all prices:",reg(P5,"ret"))
# ratings on raw results of the other half
def rate_raw(X):
    D=X.groupby(["wallet","day"]).agg(h=("pnl","sum"),usd=("usd","sum")).reset_index(); g=D.groupby("wallet"); t=g.h.mean()/g.h.std()*g.size()**.5; return t[(g.size()>=8)&(g.usd.sum()>=1000)]
Rr={h:rate_raw(A[A.half!=h]) for h in (True,False)}; rr=np.where(A.half,A.wallet.map(Rr[True]),A.wallet.map(Rr[False])).astype(float); G=w.flow(np.where(rr>1.5,1.,0),24,300); B=w.flow(np.where(rr<-1,1.,0),24,300); S=(A.G.copy(),A.B.copy()); A["G"]=np.where(G>50,1.,np.where(G<-50,-1.,0)); A["B"]=np.where(B>50,1.,np.where(B<-50,-1.,0)); P=A[k].drop_duplicates(["market","sd2","b6"]); print("rated by raw money:",(Rr[True]>1.5).sum(),"good | hedged:",reg(P,"hret"),"raw:",reg(P,"ret")); A["G"],A["B"]=S
# walk-forward: every week from 17 Nov, wallets rated on all markets that ended before
wk=np.arange(1794873600,1797900000,7*86400); g=np.zeros(len(A)); b=np.zeros(len(A)); T=A["T"].values
for i,t0 in enumerate(wk):
    r=w.rate(A[T<t0],md=8,mu=1000); m=(T>=t0)&(T<t0+7*86400); rt=A.wallet.map(r).values.astype(float); g[m]=(rt>1.5)[m]; b[m]=(rt<-1)[m]
    print(pd.to_datetime(t0,unit="s").date(),"good",(r>1.5).sum(),"bad",(r<-1).sum())
G=w.flow(g,24,300); B=w.flow(b,24,300); A["G"]=np.where(G>50,1.,np.where(G<-50,-1.,0)); A["B"]=np.where(B>50,1.,np.where(B<-50,-1.,0)); P=A[k&(T>=wk[0])].drop_duplicates(["market","sd2","b6"]); print("walk-forward since 17 Nov: hedged",reg(P,"hret"),"raw",reg(P,"ret"))
f=lambda c:A[w.base&(A.q>=.5)&(T>=wk[0])&c].drop_duplicates(["market","sd2"])
for m in (-.01,0,.01,.02): print(f"walk-forward, edge>={m}: good bought, bad not:",w.res(f((A.edge>=m)&(A.G>0)&(A.B<=0))),"\n      all:",w.res(f(A.edge>=m)))
A[["G","B"]].to_pickle("wfGB.pkl")
