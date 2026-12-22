"""One order a side in the hourly strikes and windows: does it calm v8/v9 as it calms v14? Buys 4c+ under our price (1 or 3 s old), sold into the first bid that pays the fair price"""
import noonseq as s, rest3, pandas as pd, numpy as np, sys
i=int(sys.argv[1]); late=float(sys.argv[2])
def get(f,coin):
    A=rest3.five(f,i).copy(); A["coin"]=coin; A["H"]=A.ret-A.hret; A["dyes"]=0.; A["T"]=A["T"].astype(int); A["yes"]=A.yes.astype(bool); A["wallet"]=""; return A.sort_values("ts",kind="stable").reset_index(drop=True)
def show(nm,A,**kw):
    R,n,usd,held=s.run(A,coins=tuple(A.coin.unique()),cap=1e9,day_cap=1e9,m_bid=1,y_take=0.,late=late,sell_until=1.,**kw); d0=(A.ts.max()-A.ts.min())/86400; g=R.groupby(R.index//86400).sum(); r=g.raw; f=g.raw-.9*g.h; print(f"{nm:38s} {n[0]/d0:5.1f} buys ${usd[0]/d0:5.0f}/day | raw {r.sum()/d0:+6.1f} sd {r.std():4.0f} up {100*(r>0).mean():3.0f}% worst {r.min():6.0f} | free {f.sum()/d0:+6.1f} sd {f.std():4.0f} t {f.mean()/f.std()*len(f)**.5:+.1f} = {100*f.sum()/max(usd[0],1):+.1f}% | to the end {100*held/usd[0]:.0f}%",flush=True)
for nm,f,coin,k in (("BTC strikes","hs-btc.pkl","btc",dict(lo=4.,hi=110.,q0=.3,q1=.95)),("ETH strikes","hs-eth.pkl","eth",dict(lo=4.,hi=110.,q0=.3,q1=.95)),("BTC hourly windows new","hc.pkl","btc",dict(lo=4.,hi=50.,q0=.3,q1=.9)),("BTC hourly windows old","oos-h-btc.pkl","btc",dict(lo=4.,hi=50.,q0=.3,q1=.9)),("ETH hourly windows old","oos-h-eth.pkl","eth",dict(lo=4.,hi=50.,q0=.3,q1=.9))):
    A=get(f,coin)
    for n1,k1 in (("side 5",dict(side_cap=5.)),("side 1",dict(side_cap=1.)),("side 1, 10 buys",dict(side_cap=1.,nbuy=10)),("$50, side 1",dict(side_cap=1.,usd=50.))): show(f"{nm}, {n1}",A,gap_buy=300.,**k,**k1)
