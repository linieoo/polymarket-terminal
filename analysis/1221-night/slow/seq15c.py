"""The calm rule in the 15-minute windows of one coin, 18 November to 21 December, before and since the new exchange (14 December 15:00 UTC); hedge booked at the coin's price right after the trade. seq15c.py COIN"""
import noonseq as s, pandas as pd, numpy as np, sys
c=sys.argv[1]; L=pd.read_pickle(f"w15b-{c}.pkl"); J=pd.read_pickle(f"l01-15m-{c}.pkl").groupby(["market","ts","yes"])[["f0","f1"]].first(); J=(J.f0-J.f1).reindex(L[0].set_index(["market","ts","yes"]).index).values; T1=pd.Timestamp("2026-12-14 15:00").timestamp(); D={}
for k,age in ((0,1),(1,3)):
    A=L[k].copy(); A["coin"]=c; A["H"]=A.ret-(A.hret+np.nan_to_num(J)); A["dyes"]=0.; A["T"]=A["T"].astype(int); A["yes"]=A.yes.astype(bool); A["o"]=L[1-k].f.values; D[age]=A.sort_values("ts",kind="stable").reset_index(drop=True)
B=dict(gap_buy=60.,q0=.15,q1=.95,y_take=-.01,side_cap=1.,nbuy=10,cap=1e9,day_cap=1e9,m_bid=1,y_lim=1.,sell_until=.5,lo=1.5,hi=13.,coins=(c,))
def show(nm,age,both=False,late=0.,**k):
    A=D[age]; m=k.get("m_buy",.04); blk=(np.minimum(A.f,A.o)-A.q-.01*A.q*(1-A.q)<m).values if both else None; o=[]
    for new in (0,1):
        z=((A.ts>=T1) if new else (A.ts<T1)).values; X=A[z].reset_index(drop=True); R,n,usd,held=s.run(X,block=None if blk is None else blk[z],late=late,**{**B,**k}); d=(X.ts.max()-X.ts.min())/86400; ff=R.raw-.9*R.h; g=R.raw.groupby(R.index//86400).sum(); o.append(f"{n[0]/d:4.0f} buys ${usd[0]/d:5.0f}/day free {ff.sum()/d:+6.1f} (t {ff.mean()/ff.std()*len(ff)**.5:+.1f}) = {100*ff.sum()/max(usd[0],1):+5.1f}% raw {R.raw.sum()/d:+6.1f}, up {(g>0).sum():2d} of {len(g):2d}")
    print(f"{c} {nm:32s} | before {o[0]} | since {o[1]}",flush=True)
show("1 s old",1); show("3 s old",3); show("1 s old, next trade 2+ s later",1,late=2.); show("cheap at 1 s and 3 s",1,both=True); show("cheap at both, next trade",1,both=True,late=2.); show("both, 6c",1,both=True,m_buy=.06); show("both, 1.5-8 min left",1,both=True,hi=8.); show("both, 5 orders a side",1,both=True,side_cap=5.)
