"""Against the last trader, with the spreads of the live books instead of 1c everywhere (median spread tonight: spreads.py)"""
import calm2, json, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
R='"new":1,"q0":0.15,"q1":0.95'; S={"v17":'"lam":0,"quiet":0.04,"busy":0.04,"yt":-0.01',"v19":'"lam":0.5,"quiet":0.03,"busy":0.03,"yt":-0.01',"v22":'"lam":0.5,"quiet":0.02,"busy":0.02,"yt":-0.01',"v25":'"lam":1,"quiet":0.02,"busy":0.02,"yt":0',"v28":'"lam":0,"quiet":0.02,"busy":0.02,"yt":0',"v28b":'"lam":0,"quiet":0.02,"busy":0.02,"yt":0,"usd":50'}; import sys; S={k:v for k,v in S.items() if len(sys.argv)<2 or k in sys.argv[1].split(",")}
SP={"hourly windows":dict(btc=.01,eth=.02,sol=.04,xrp=.03),"4-hour windows":dict(btc=.03,eth=.01,sol=.05,xrp=.03),"noon":dict(btc=.02,eth=.02,sol=.05,xrp=.05),"daily windows":dict(btc=.02,eth=.02,sol=.04,xrp=.03),"hourly strikes":dict(btc=.08,eth=.08,sol=.1,xrp=.1)}
def go(a):
    n,l,k,c=a; o=json.loads("{%s,%s}"%(R,S[n])); o.update(only=k,opp=SP[k][c],late=l); D,put,nb,_,_=calm2.one((c,o)); return D,put,nb
if __name__=="__main__":
    J=[(n,l,k,c) for n in S for l in (0,1) for k in SP for c in ("btc","eth","sol","xrp")]
    with ProcessPoolExecutor(4) as ex: Z=dict(zip(J,ex.map(go,J)))
    for n in S:
        for l in (0,1):
            D=sum(Z[n,l,k,c][0] for k in SP for c in ("btc","eth","sol","xrp")); put=sum(Z[n,l,k,c][1] for k in SP for c in ("btc","eth","sol","xrp")); nb=sum(Z[n,l,k,c][2] for k in SP for c in ("btc","eth","sol","xrp")); r=D["2026-11-18":]
            print(f"{n} {'late ' if l else 'first'} {nb/95:4.0f} buys ${put/95:5.0f}/day {100*D.sum()/put:+5.1f}% | {D.mean():+6.1f} sd {D.std():3.0f} up {100*(D>0).mean():3.0f}% worst {D.min():5.0f} | since 18 Nov {r.mean():+6.1f} | "+" ".join(f"{k} {sum(Z[n,l,k,c][0] for c in ('btc','eth','sol','xrp')).mean():+.0f}" for k in SP),flush=True)
