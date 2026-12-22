"""The calm rule in the 15-minute windows of Solana, XRP and Ether since the new exchange (NEX): one $20 order a side, sold from 1c under the fair price"""
import noonseq as s, rest3, pandas as pd, numpy as np, sys
g=lambda f,i:pd.read_pickle(f)[i]
def get(c,k):
    try: A=rest3.ext(g(f"w15b-{c}.pkl",k),f"l01-15m-{c}.pkl")
    except Exception as e: A=g(f"w15b-{c}.pkl",k); print(c,"old hedge",repr(e)[:60])
    A=A.copy(); A["coin"]=c; A["H"]=A.ret-A.hret; A["dyes"]=0.; A["T"]=A["T"].astype(int); A["yes"]=A.yes.astype(bool); return A.sort_values("ts",kind="stable").reset_index(drop=True)
def show(nm,A,late,**kw):
    R,n,usd,held=s.run(A,coins=tuple(A.coin.unique()),cap=1e9,day_cap=1e9,m_bid=1,y_lim=1.,late=late,sell_until=.5,lo=1.5,hi=13.,**kw); d0=(A.ts.max()-A.ts.min())/86400; G=R.groupby(R.index//86400).sum(); r=G.raw; f=G.raw-.9*G.h; ff=R.raw-.9*R.h; print(f"{nm:44s} {n[0]/d0:5.1f} buys ${usd[0]/d0:5.0f}/day | raw {r.sum()/d0:+6.1f} sd {r.std():4.0f} up {(r>0).sum():.0f} of {len(r)} worst {r.min():6.0f} | free {f.sum()/d0:+6.1f} (t {ff.mean()/ff.std()*len(ff)**.5:+.1f}) = {100*f.sum()/max(usd[0],1):+.1f}% | to the end {100*held/max(usd[0],1):.0f}%",flush=True)
B=dict(gap_buy=60.,q0=.15,q1=.95,y_take=-.01,side_cap=1.,nbuy=10)
for c in ("sol","xrp","eth"):
    for k,age in ((0,1),(1,3)):
        A=get(c,k); 
        if k==0: print(c,pd.to_datetime([A.ts.min(),A.ts.max()],unit="s").strftime("%d %b %H:%M").tolist(),len(A))
        N=A[A.ts>=pd.Timestamp("2026-12-14 15:00").timestamp()].reset_index(drop=True)
        for nm,late in (("at the signal",0.),("next trade 2+ s later",2.)): show(f"{c} price {age} s old, {nm}",N,late,**B)
        show(f"{c} price {age} s old, 5 orders, at fair",N,0.,**{**B,"side_cap":5.,"y_take":0.}); show(f"{c} price {age} s old, 6c",N,0.,**{**B,"m_buy":.06})
        O=A[A.ts<pd.Timestamp("2026-12-14 15:00").timestamp()].reset_index(drop=True)
        if len(O)>1000: show(f"{c} price {age} s old, BEFORE the new exchange",O,0.,**B)
