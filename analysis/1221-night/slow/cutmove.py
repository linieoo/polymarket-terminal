"""Who opened the gap: the coin (our price jumped in the last seconds, a race) or somebody in the market (his price moved away, no race)? Positions of cutby.py split by the part of the gap that the coin's own last 10/30/60 s made."""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, slowall, warnings; warnings.filterwarnings("ignore")
slowall.START="2026-08-31"
s=open("cutsum.py").read(); exec(s[:s.index("O[\"left_b\"]")])
L=[]
for c in ("btc","eth","sol","xrp"):
    x=slowall.Spot(c); z=O[(O.coin==c)|((O.coin=="b3")&(c=="btc"))].copy(); t=z.ts.values.astype(float); p=x(t)
    for w in (5,10,30,60,300): z[f"m{w}"]=z.dy.values*np.log(p/x(t-w))*100
    L.append(z)
O=pd.concat(L); O.to_pickle("cutmove.pkl"); late=O["mode"]=="late"; W=O[O.kind!="noon"].copy()
for w in (5,10,30,60,300):
    W["b"]=pd.cut(W[f"m{w}"],[-9,-.03,-.01,-.003,.003,.01,.03,.06,9]); show(f"our price's move by the coin in the last {w} s, in our direction, $","b",W)
W["share"]=pd.cut(W.m30/W.gap,[-99,-.25,.25,.5,1,99],labels=["against us","none","up to half","half to all","all of it"])
W["nn3"]=pd.cut(W.nn,[0,21,1e9],right=False,labels=["quiet","busy"])
for a,x in W.groupby("nn3",observed=True): show(f"{a}: share of the gap made by the coin's last 30 s","share",x)
