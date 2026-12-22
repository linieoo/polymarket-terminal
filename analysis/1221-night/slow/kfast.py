"""Kalshi's hourly strikes as second fair price for everything on Polymarket that ends at a full hour. Every second: its trades of the last minute or so, turned into a
shift and a width relative to our own chances (weighted line through the points), so that any strike and any moment can be read off.   kfast.py btc|eth  -> kf-<coin>.pkl"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist, warnings; warnings.filterwarnings("ignore")
from scipy.stats import t as TD; from scipy.signal import lfilter; from oos import CUT; import kalshi_an as ka
TAU=40.; SER={"btc":"KXBTCD","eth":"KXETHD"}
def zz(f,left,yes,G):
    nu=np.interp(np.log(np.maximum(left,1)),hist.LL,G.nu); p=np.clip(np.where(yes,f,1-f),1e-5,1-1e-5); return TD.isf(p,nu),nu
def build(coin,tau=TAU):
    M,T=ka.load(SER[coin],coin); G=hist.Fix(coin,CUT[coin]); X=G.X; M=M[(M["T"]<=X.end-60)&(M["T"]>X.s0+20000)]; avg=lambda t: np.mean([X(t-k) for k in range(1,61)],axis=0)
    ev=M.groupby("T").final.first().dropna(); base=ev/avg(ev.index.values); prev=base.shift(1).fillna(base.mean()); M["b"]=M["T"].map(prev); M=M[M.b.notna()&M.result.isin(["yes","no"])]; M["win"]=(M.result=="yes").astype(float); M["lo"]=M.lo/M.b; M=M[np.isinf(M.hi)]
    T=T[T.market.isin(M.index)]; T=T.assign(yes=T.taker=="yes",q=np.where(T.taker=="yes",T.price,1-T.price)).join(M[["T"]],on="market"); T=T[(T.ts<T["T"]-90)&(T.ts>T["T"]-7200)&(T.q>.03)&(T.q<.97)]; T=T.groupby(["market","ts","yes","q"],as_index=False).agg(size=("size","sum")).sort_values("ts")
    K=hist.join(G,M[["lo","hi","T","win"]].assign(T=M["T"]-40),T[["market","ts","yes","q","size"]],1); K["T"]=(K["T"]+40).astype(int); K["left"]+=40/60; K["z"],K["nu"]=zz(K.f.values,K.left.values,K.yes.values,G); pm=np.clip(np.where(K.yes,K.q-.007,1-K.q+.007),.01,.99); K["y"]=TD.isf(pm,K.nu); K=K[(K.z.abs()<2.5)&(K.y.abs()<2.5)]
    K["w"]=np.minimum(K["size"]*K.q,200)/200*TD.pdf(K.y,K.nu)**2/.015**2*.2; out={}; d=np.exp(-1/tau)
    for Te,g in K.groupby("T"):
        s=(g.ts.values-(Te-7200)).astype(int); B=lambda v:lfilter([1.],[1.,-d],np.bincount(s,v,minlength=7200)); w,z,y=g.w.values,g.z.values,g.y.values; S0,S1,S2,Y0,Y1,n=B(w),B(w*z),B(w*z*z),B(w*y),B(w*z*y),B(np.ones(len(w)))
        r=1/.2**2; A11,A12,A22=S0+r,S1,S2+r; b1,b2=Y0,Y1+r; det=A11*A22-A12**2; out[int(Te)]=np.c_[(A22*b1-A12*b2)/det,(A11*b2-A12*b1)/det,n].astype(np.float32)
    pd.to_pickle(out,f"kf-{coin}.pkl"); return out,G
def fk(J,P,G,lag=1,Tc="T"):
    """Kalshi's chance for the side bought in each row of J (T = full hour), with what was known `lag` seconds before the trade"""
    a=np.full(len(J),np.nan); b=a.copy(); n=np.zeros(len(J)); Te=J[Tc].values.astype(int); s=J.ts.values.astype(int)-Te+7200-lag
    for u in np.unique(Te):
        if u in P: i=np.nonzero((Te==u)&(s>=0)&(s<7200))[0]; v=P[u][s[i]]; a[i],b[i],n[i]=v[:,0],v[:,1],v[:,2]
    z,nu=zz(J.f.values,J.left.values,J.yes.values.astype(bool),G); p=TD.sf(a+b*z,nu); return np.where(J.yes.astype(bool),p,1-p),a,b,n
def tst(y,k,w=None):
    if len(y)<9: return f"few {len(y)}"
    w=np.ones(len(y)) if w is None else np.asarray(w); g=pd.DataFrame(dict(y=np.asarray(y)*w,w=w)).groupby(np.asarray(k)).sum(); m=g.y.sum()/g.w.sum(); return f"{100*m:+.1f} (t {m/(np.sqrt(((g.y-g.w*m)**2).sum())/g.w.sum()):+.1f}, {len(y)})"
def report(J,nm,key,fr=.01,l0=4,l1=110,gap=300):
    from vsize import buys
    J=J[(J.n>=3)&np.isfinite(J.fk)&(J.left>=2)&(J.q>=.05)&(J.q<=.95)].copy(); fe=fr*J.q*(1-J.q); J["y"]=J.ret-.9*(J.ret-J.hret)+fe; J["g"]=J.f-J.q; J["gk"]=J.fk-J.q; J["k"]=J[key]; print(f"== {nm}: {len(J)} trades with Kalshi's price, {J.k.nunique()} hours, shift {J.a.quantile(.1):+.2f}..{J.a.quantile(.9):+.2f}, width {J.b.quantile(.1):.2f}..{J.b.quantile(.9):.2f}, sd of ours minus Kalshi's {100*(J.f-J.fk).std():.1f}c")
    for cols in (["g"],["gk"],["g","gk"]):
        X=np.c_[np.ones(len(J)),J[cols].values]; I=np.linalg.inv(X.T@X); be=I@(X.T@J.y.values); e=J.y.values-X@be; S=pd.DataFrame(X*e[:,None]).groupby(J.k.values).sum().values; V=I@(S.T@S)@I; print("   result on",", ".join(f"{n} {b:+.2f}±{s:.2f}" for n,b,s in zip(["flat"]+["our gap" if c=="g" else "Kalshi's gap" for c in cols],be,np.sqrt(np.diag(V)))))
    F=J.copy(); F["q"]=1-J.q+.01; F["f"]=1-J.f; F["fk"]=1-J.fk; F["won"]=1-J.won; F["yes"]=~J.yes.astype(bool); f2=fr*F.q*(1-F.q); F["ret"]=F.won-F.q-f2; F["hret"]=F.ret+(J.ret-J.hret)
    for t,D in (("with the taker",J),("against him",F)):
        fe=fr*D.q*(1-D.q); o=D.f-D.q-fe; k=D.fk-D.q-fe
        for rn,ed in (("ours",o),("Kalshi's",k),("average",(o+k)/2),("both",np.minimum(o,k))):
            r=[]
            for m in (.03,.05):
                P=buys(D.assign(edge=ed),gap=gap,nmax=5,l0=l0,l1=l1,q0=.2,q1=.93,m=m); y=P.ret-.9*(P.ret-P.hret); r.append(f"{100*m:.0f}c+: {tst(y/P.q,P.k)}%")
            print(f"   {t:14s} {rn:9s} "+" | ".join(r))
if __name__=="__main__":
    c=sys.argv[1]; P,G=build(c); J=pd.read_pickle(f"hs-{c}.pkl"); print(c,len(P),"hours of Kalshi")
    for lag,i in ((1,1),(3,3)): A=J[i][J[i]["T"].isin(P)].copy(); A["fk"],A["a"],A["b"],A["n"]=fk(A,P,G,lag); report(A,f"{c} hourly strikes, prices {lag} s old","T")
