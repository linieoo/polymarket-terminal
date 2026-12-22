"""15-minute windows of SOL, XRP, ETH since the new exchange: which offers are good? The calm rule on parts: cheap for our price of 1 s and of 3 s ago, time left, price, size of the offer, the coin's last move"""
import noonseq as s, pandas as pd, numpy as np, sys
g=lambda f:pd.read_pickle(f); T0=pd.Timestamp("2026-12-14 15:00").timestamp(); D={}
for c in ("sol","xrp","eth"):
    L=g(f"w15b-{c}.pkl"); a,b=L[0],L[1]; assert (a.ts.values==b.ts.values).all() and np.allclose(a.q.values,b.q.values); a=a.copy(); a["f3"]=b.f.values; a["coin"]=c; a["H"]=a.ret-a.hret; a["dyes"]=0.; a["T"]=a["T"].astype(int); a["yes"]=a.yes.astype(bool); D[c]=a[a.ts>=T0].sort_values("ts",kind="stable").reset_index(drop=True)
B=dict(gap_buy=60.,q0=.15,q1=.95,y_take=-.01,side_cap=1.,nbuy=10,cap=1e9,day_cap=1e9,m_bid=1,y_lim=1.,sell_until=.5,lo=1.5,hi=13.)
def tot(nm,flt=None,fcol="f",late=0.,**k):
    o=[]; u=0; n=0
    for c,A in D.items():
        A=A.copy(); fee=.01*A.q*(1-A.q)
        if fcol=="min": A["fbuy"]=np.minimum(A.f,A.f3)
        elif fcol=="f3": A["fbuy"]=A.f3
        else: A["fbuy"]=A.f
        bad=np.zeros(len(A),bool) if flt is None else ~flt(A)
        # buys are judged by fbuy, sales by the price 1 s old: move the difference into q-independent edge by masking
        A.loc[bad|(A.fbuy-A.q-fee<k.get("m_buy",.04)),"block"]=1.; A["block"]=A.get("block",0.).fillna(0.)
        R,x,usd,h=run(A,late,**k); d0=(A.ts.max()-A.ts.min())/86400; o.append(((R.raw-.9*R.h).sum()/d0,R.raw.sum()/d0,x[0]/d0,usd[0]/d0,(R.raw-.9*R.h)))
    f=sum(x[0] for x in o); se=np.sqrt(sum((x[4]**2).sum()/((x[4].index.max()-x[4].index.min())/86400)**2 for x in o)); print(f"{nm:46s} {sum(x[2] for x in o):5.0f} buys ${sum(x[3] for x in o):6.0f}/day | free {f:+6.1f} (t {f/se:+.1f}) = {100*f/max(sum(x[3] for x in o),1):+5.1f}% | raw {sum(x[1] for x in o):+6.1f} | sol {o[0][0]:+.0f} xrp {o[1][0]:+.0f} eth {o[2][0]:+.0f}",flush=True)
def run(A,late,**k):
    kw={**B,**k}; q=A.q.values.copy()
    # blocked rows cannot be bought: give them a fair price too low for a buy but keep sales right by working on a copy of the condition
    A2=A.copy(); 
    return s.run(A2,coins=tuple(A.coin.unique()),late=late,block=A.block.values>0,**kw)
if __name__=="__main__":
    src=open("noonseq.py").read()
    if "block=None" not in src:
        src=src.replace("def run(A,**kw):\n    c={**DEF,**kw}","def run(A,block=None,**kw):\n    c={**DEF,**kw}").replace("e_exit=(pm-fee-fo>=c[\"y_take\"])","e_buy=e_buy if block is None else e_buy&~block; e_exit=(pm-fee-fo>=c[\"y_take\"])"); open("noonseq.py","w").write(src); import importlib; importlib.reload(s)
    tot("price 1 s old"); tot("cheap for 1 s old AND 3 s old price",fcol="min"); tot("... and one trade later 2+ s",fcol="min",late=2.); tot("... 6c",fcol="min",m_buy=.06)
    for a,b in ((1.5,4),(4,8),(8,13)): tot(f"both, {a}-{b} min left",fcol="min",lo=a,hi=b)
    for a,b in ((.05,.15),(.15,.3),(.3,.5),(.5,.7),(.7,.85),(.85,.95)): tot(f"both, price {100*a:.0f}-{100*b:.0f}c",fcol="min",q0=a,q1=b)
    tot("both, offers under $10",lambda A:A["size"]*A.q<10,"min"); tot("both, offers over $50",lambda A:A["size"]*A.q>50,"min"); tot("only fresh: cheap now, not 3 s ago",lambda A:A.f3-A.q-.01*A.q*(1-A.q)<.04)
