"""Kalshi's price as a second opinion on Polymarket's hourly strikes: volatility level and shift fitted to Kalshi's trades of the last two minutes.  kp.py [btc] [seconds back]"""
import sys,re; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist, warnings; warnings.filterwarnings("ignore")
from scipy.stats import t as TD; from oos import CUT; import kalshi_an as ka
coin=sys.argv[1] if len(sys.argv)>1 else "btc"; back=int(sys.argv[2]) if len(sys.argv)>2 else 120; ser={"btc":"KXBTCD","eth":"KXETHD"}[coin]
M,T=ka.load(ser,coin); G=hist.Fix(coin,CUT[coin]); X=G.X; M=M[(M["T"]<=X.end-60)&(M["T"]>X.s0+20000)]; avg=lambda t: np.mean([X(t-k) for k in range(1,61)],axis=0); ev=M.groupby("T").final.first().dropna(); base=(ev/avg(ev.index.values)).rename("b"); prev=base.shift(1).fillna(base.mean()); M["b"]=M["T"].map(prev); M=M[M.b.notna()&M.result.isin(["yes","no"])]; M["win"]=(M.result=="yes").astype(float)
M["lo"]=M.lo/M.b; M["hi"]=np.where(np.isfinite(M.hi),M.hi/M.b,np.inf); M=M[np.isinf(M.hi)]; T=T[T.market.isin(M.index)]; T=T.assign(yes=T.taker=="yes",q=np.where(T.taker=="yes",T.price,1-T.price)).join(M[["T"]],on="market"); T=T[(T.ts<T["T"]-120)&(T.ts>T["T"]-7200)&(T.q>.03)&(T.q<.97)]; T["u"]=T.ts//5; T=T.groupby(["market","u","yes","q"],as_index=False).agg(ts=("ts","max"),size=("size","sum")).sort_values("ts")
K=hist.join(G,M[["lo","hi","T","win"]].assign(T=M["T"]-40),T[["market","ts","yes","q","size"]],1); K["T"]=(K["T"]+40).astype(int); K["left"]+=40/60
def zz(J): nu=np.interp(np.log(np.maximum(J.left,1)),hist.LL,G.nu); p=np.clip(np.where(J.yes,J.f,1-J.f),1e-5,1-1e-5); return TD.isf(p,nu),nu
K["z"],K["nu"]=zz(K); K["pm"]=np.where(K.yes,K.q-.007,1-K.q+.007); K=K[(K.z.abs()<2.5)].sort_values("ts")
gl=np.exp(np.linspace(-.6,.6,25)); gd=np.linspace(-.6,.6,25)
def implied(P):
    """level and shift of Kalshi's prices just before each trade of P (columns T, ts, z, nu)"""
    out=np.full((len(P),4),np.nan); by={t:g for t,g in K.groupby("T")}
    for n,(Te,ts) in enumerate(zip(P["T"].values,P.ts.values)):
        g=by.get(int(Te)); 
        if g is None: continue
        a,b=np.searchsorted(g.ts.values,[ts-back,ts-1]); 
        if b-a<8: continue
        z=g.z.values[a:b]; p=g.pm.values[a:b]; w=np.minimum(g["size"].values[a:b]*g.q.values[a:b],200.)*np.exp(-(ts-g.ts.values[a:b])/40); nu=g.nu.values[a:b].mean(); w=w/w.sum()
        Zs=(z[None,None,:]-gd[None,:,None])/gl[:,None,None]; e=((TD.sf(Zs,nu)-p)**2*w).sum(-1)+2e-5*(np.log(gl)[:,None]**2/.04+gd[None,:]**2/.04); i,j=np.unravel_index(e.argmin(),e.shape); out[n]=(gl[i],gd[j],b-a,e[i,j]**.5)
    return out
if __name__=="__main__":
    J=pd.read_pickle(f"hs-{coin}.pkl")[2]; J=J[J["T"].isin(K["T"].unique())&(J.left>=3)&(J.left<=118)&(J.q>.04)&(J.q<.96)].reset_index(drop=True); J["z"],J["nu"]=zz(J); O=implied(J); J[["lam","shift","cnt","err"]]=O; J=J[J.cnt>0]; pl=TD.sf((J.z-J["shift"])/J.lam,J.nu); J["fk"]=np.where(J.yes,pl,1-pl); fee=.01*J.q*(1-J.q); J["y"]=J.ret-.9*(J.ret-J.hret)+fee; J["g"]=J.f-J.q; J["gk"]=J.fk-J.q; J["fee"]=fee; J.to_pickle(f"kp-{coin}.pkl")
    print("Polymarket trades with a Kalshi price",len(J),"events",J["T"].nunique(),"| Kalshi level",np.round(np.quantile(J.lam,[.1,.5,.9]),2),"shift",np.round(np.quantile(J["shift"],[.1,.5,.9]),2),"fit error c",round(100*J.err.median(),2),"| sd of ours - Kalshi's c",round(100*(J.f-J.fk).std(),2),"mean gap ours",round(100*J.g.mean(),2),"Kalshi",round(100*J.gk.mean(),2))
    def reg(cols):
        X_=np.c_[np.ones(len(J)),J[cols].values]; A=X_.T@X_; be=np.linalg.solve(A,X_.T@J.y.values); e=J.y.values-X_@be; S=pd.DataFrame(X_*e[:,None]).groupby(J["T"].values).sum().values; V=np.linalg.inv(A)@(S.T@S)@np.linalg.inv(A); print("  result on",", ".join(f"{c} {b:+.2f} (se {s:.2f})" for c,b,s in zip(["flat"]+cols,be,np.sqrt(np.diag(V)))),"sd left",round(e.std(),4))
    reg(["g"]); reg(["gk"]); reg(["g","gk"])
    for nm,c in (("ours",J.g-fee),("Kalshi's",J.gk-fee),("both (average)",(J.g+J.gk)/2-fee),("the smaller",np.minimum(J.g,J.gk)-fee)):
        for m in (.03,.05):
            d=J[(c>=m)&(J.q>=.05)&(J.q<=.95)]; w=np.minimum(d["size"]*d.q,50); r=(d.y-d.fee)/d.q; e=(r*w).groupby(d["T"]).sum(); print(f"  gap to {nm} {100*m:.0f}c+: {len(d)} trades, ${w.sum():.0f}, earns {100*(r*w).sum()/w.sum():+.1f}% (t {e.mean()/e.std()*len(e)**.5:+.1f})")
