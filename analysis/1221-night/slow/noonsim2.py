"""The planned v14 on the trades of 1 Nov - 20 Dec: buys 4c+ under the fair price, bids 5c under it, everything sold by a limit order 2c over it, 12 hours to 15 minutes before noon, $20 each. How much does a limit on the exposure (dollars per 1 % move) calm it, and what does it cost?"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from rest2 import fills; from vsize import buys
A=pd.read_pickle("B12j.pkl"); A["T"]=A["T"].astype(int); A["yes"]=A.yes.astype(bool); A=A[(A.left>=2)].sort_values(["market","ts"],kind="stable").reset_index(drop=True); days=(A.ts.max()-A.ts.min())/86400
def exits(A,P,y=.02,wait=1,minl=2.):
    mk=A.market.values; s=np.r_[0,np.nonzero(mk[1:]!=mk[:-1])[0]+1,len(mk)]; loc={mk[a]:(a,b) for a,b in zip(s[:-1],s[1:])}; ts=A.ts.values; yes=A.yes.values; q=A.q.values; ask=np.ceil((A.f.values+y)*100-1e-9)/100; H=(A.ret-A.hret).values; r1=[];h1=[];t1=[]
    for r in P.itertuples():
        a,b=loc[r.market]; i=slice(a+np.searchsorted(ts[a:b],r.ts+wait),b); hit=np.nonzero((yes[i]==r.yes)&(q[i]>=ask[i]+.004)&(ask[i]<.99))[0]
        if len(hit): k=i.start+hit[0]; r1.append(ask[k]-r.q-r.fee); h1.append(r.h-H[k]); t1.append(ts[k])
        else: r1.append(r.won-r.q-r.fee); h1.append(r.h); t1.append(r.T)
    P["pnl"]=r1; P["hh"]=h1; P["out"]=t1; return P
def trades(m=.04,mr=.05,usd=20.,lo=15,hi=720):
    T=buys(A[A.left<=hi],gap=600,nmax=5,l0=lo,l1=hi,q0=.2,q1=.95,m=m).copy(); T["h"]=T.ret-T.hret; T["fee"]=.01*T.q*(1-T.q); T["u"]=np.minimum(usd,T["size"]*T.q); T["how"]="buy"
    R=fills(A[A.left<=hi],mr,lo,l1=hi,gap=300,cap=usd); R["fee"]=0.; R["how"]="bid"; R=R.merge(A[["market","coin"]].drop_duplicates("market"),on="market",how="left")
    c=["market","T","ts","yes","q","won","h","left","u","fee","how","coin"]; P=pd.concat([T[c],R[c]]).sort_values("ts").reset_index(drop=True); return exits(A,P)
def slopes(P):
    """dollars per 1 % move of the coin for each trade: from the hedge per share (regression-free): finite difference of the fair price"""
    import fix12, slowlib; from scipy.stats import t as TD; M=slowlib.markets(); d=np.zeros(len(P))
    for coin in ("btc","eth"):
        Q,F,var,par=fix12.model(coin); k=(P.coin==coin).values; X=P[k]; m=M.reindex(X.market); lo,hi=m.lo.values.astype(float),m.hi.values.astype(float); ii=np.minimum(F.idx(X.ts.values.astype(float)),len(Q.L)-1); h=X.left.values; sd=np.sqrt(var(ii,h)); LS=fix12.LS; a=np.interp(np.log(h),np.log(LS),[p[0] for p in par]); nu=np.interp(np.log(h),np.log(LS),[p[1] for p in par]); S=np.exp(F.lp[np.clip(((X.ts.values-F.t0)//60).astype(int)-1,0,len(F.lp)-1)])
        def p(s): up=lambda K:TD.sf(np.log(np.maximum(K,1e-9)/s)/sd*a,nu); return np.where(lo>0,up(lo),1.)-np.where(np.isfinite(hi),up(np.where(np.isfinite(hi),hi,1.)),0.)
        d[k]=(p(S*1.002)-p(S*.998))/.004*.01*np.where(X.yes,1,-1)
    P["d"]=d*P.u/P.q; return P
def sim(P,cap):
    keep=np.zeros(len(P),bool); op={"btc":[],"eth":[]}
    for i,r in enumerate(P[["ts","coin","d","out"]].itertuples(index=False)):
        o=op[r.coin]=[x for x in op[r.coin] if x[0]>r.ts]; n=sum(x[1] for x in o)
        if abs(n+r.d)>cap and abs(n+r.d)>abs(n): continue
        keep[i]=True; o.append((r.out,r.d))
    return P[keep]
def show(nm,P):
    w=P.u/P.q; raw=(P.pnl*w).groupby(P["T"]).sum(); fr=((P.pnl-.9*P.hh)*w).groupby(P["T"]).sum(); n=len(raw); print(f"{nm:26s} {len(P)/days:5.1f} trades/day ${P.u.sum()/days:5.0f} | raw {raw.sum()/days:+6.1f}/day sd {raw.std():4.0f} days up {100*(raw>0).mean():.0f}% worst {raw.min():.0f} | direction-free {fr.sum()/days:+6.1f}/day sd {fr.std():4.0f} (t {fr.mean()/fr.std()*n**.5:.1f}) = {100*fr.sum()/P.u.sum():+.1f}% | hold {((P.out-P.ts)/60).median():.0f} min median",flush=True)
if __name__=="__main__":
    P=slopes(trades()); P.to_pickle("noonsim2.pkl"); show("no limit",P)
    for c in (160,80,40,20,10): show(f"exposure up to ${c} per 1%",sim(P,c))
    for h in ("buy","bid"): show("only "+h+"s",P[P.how==h])
    for a,b in ((15,180),(180,720)): show(f"{a/60:.1f}-{b/60:.0f} h",P[(P.left>=a)&(P.left<b)])
