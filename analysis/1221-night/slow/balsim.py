"""Value bot on slow markets that keeps its total Bitcoin/Ether exposure near zero (in dollars gained per +1 % move)."""
import sys; sys.path.insert(0,"/home/user/audit/slow"); import numpy as np, pandas as pd, fair, slowall as sa, slowlib as sl, pickle, os
F={c:fair.Fair(sa.SY[c]) for c in ("btc","eth")}; X={c:sa.Spot(c) for c in ("btc","eth")}; M=sl.markets()
class R: pass
def val(c,m,t,S):
    r=M.loc[m]; return float(sa.value(F[c],r,np.array([float(t)]),np.array([S]),float(r["T"]))[0])
def delta(c,m,yes,t):
    S=float(X[c](np.array([t-2]))[0]); e=2e-3; d=(val(c,m,t,S*(1+e))-val(c,m,t,S*(1-e)))/(2*e)*.01; return d if yes else -d     # dollars a share per +1 %
def sim(T,emin,qlo,qhi,lmin,lmax,cap=None,gap=12.,maxn=1,usd=50.,ev_max=400.,edge_col="edge"):
    Y=T[(T[edge_col]>=emin)&(T.q>=qlo)&(T.q<=qhi)&(T.left>=lmin)&(T.left<=lmax)&(T["size"]*T.q>=5)].sort_values("ts"); last={};cnt={};ev={};opn=[];keep=[];net=[]
    for r in Y[["market","yes","ts","event","coin","T","q"]].itertuples():
        k=(r.market,r.yes)
        if (r.market,not r.yes) in cnt or cnt.get(k,0)>=maxn or r.ts-last.get(k,-1e18)<gap*3600 or ev.get(r.event,0)+usd>ev_max: continue
        if cap is not None:
            opn=[o for o in opn if o[4]>r.ts+60]; n0=sum(delta(o[0],o[1],o[2],r.ts)*o[3] for o in opn); d=delta(r.coin,r.market,r.yes,r.ts)*usd/r.q
            if abs(n0+d)>cap and abs(n0+d)>=abs(n0): continue
            net.append(n0+d)
        opn.append((r.coin,r.market,r.yes,usd/r.q,r.T)); keep.append(r.Index); last[k]=r.ts; cnt[k]=cnt.get(k,0)+1; ev[r.event]=ev.get(r.event,0)+usd
    P=Y.loc[keep].copy(); P["sh"]=usd/P.q; P["pnl"]=P.ret*P.sh; P["hpnl"]=P.hret*P.sh; return P,net
if __name__=="__main__":
    import botsim as b
    A=pd.concat([pd.read_pickle(f"J-{k}.pkl") for k in ("above-btc","above-eth","between-btc","between-eth")]).reset_index(drop=True)
    for nm,l0,l1 in (("2-7 days left",2880,10080),("1-3 days",1440,4320),("1-24 h",60,1440)):
        for cap in (None,20.,8.):
            P,net=sim(A,.02,.6,.97,l0,l1,cap=cap); b.line(P,f"{nm}, exposure cap {cap}"); print("     yes share",round(P.yes.mean(),2),"by coin/kind",P.groupby(["coin","kind"]).pnl.sum().round(0).to_dict())
