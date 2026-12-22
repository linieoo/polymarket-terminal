import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, hist, re, warnings; warnings.filterwarnings("ignore")
from oos import CUT,winner
J=pd.read_pickle("hswho.pkl"); w=[x for x in J.wallet.unique() if x.startswith("0xe3eeb127")][0]; print(w); D=J[J.wallet==w].copy(); D["d"]=pd.to_datetime(D.ts,unit="s"); print("first",D.d.min(),"last",D.d.max(),"per day",D.groupby(D.d.dt.date).size().to_dict()); print("coins",D.groupby("coin").agg(n=("usd","size"),usd=("usd","sum"),free=("y","sum")).round().to_dict("index")); print("hours UTC",D.groupby(D.d.dt.hour).usd.sum().round().astype(int).to_dict())
def r(g): e=g.groupby("T").y.sum(); return f"{len(g)} trades ${g.usd.sum():.0f} {100*g.y.sum()/g.usd.sum():+.1f}% (t {e.mean()/e.std()*len(e)**.5:+.1f})" if len(e)>5 else f"{len(g)}"
for nm,col,cuts in (("our gap",100*D.edge,(-50,-5,-3,-2,-1,0,1,2,3,5,50)),("price",100*D.q,(0,10,30,50,70,80,90,95,100)),("minutes left",D.left,(0,5,10,20,30,40,50,60,90,130))):
    print(nm,{f"{a}..{b}":r(D[(col>=a)&(col<b)]) for a,b in zip(cuts,cuts[1:])})
print("sides",{str(k):r(g) for k,g in D.groupby(["side","yes"])}); print("weeks",{k:r(g) for k,g in D.groupby(D.d.dt.strftime("%U"))})
# speed: our gap with older and newer prices
for coin in ("btc","eth"):
    x=D[D.coin==coin]; o=J[(J.coin==coin)&(J.wallet!=w)].sample(3000,random_state=1); G=hist.Fix(coin,CUT[coin]); M,_=hist.load("s",coin); M["lo"]=[float((re.search(r"above \$?([\d,.]+?),? on",q or "") or [0,"nan"])[1].replace(",","")) for q in M.question]; M["hi"]=np.inf; M["win"]=M.prices.map(winner); M["T"]=M["T"].astype(int); a=[];b=[]
    for lag in (-30,-10,-5,-3,-2,-1,0,1,2,3,5,10): a.append(100*hist.join(G,M[["lo","hi","T","win"]],x[["market","ts","yes","q","size"]],lag).edge.mean()); b.append(100*hist.join(G,M[["lo","hi","T","win"]],o[["market","ts","yes","q","size"]],lag).edge.mean())
    print(coin,"our gap with prices of t+30 +10 +5 +3 +2 +1 0 -1 -2 -3 -5 -10 s: this trader",np.round(a,2),"others",np.round(b,2))
