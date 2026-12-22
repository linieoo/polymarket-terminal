"""Do results line up with the model's edge? One row per window, side and 20 s (first trade), any coin's 5-minute windows"""
import sys; sys.path[:0]=["/home/user/audit/work"]; import numpy as np, pandas as pd, altz, altconv, warnings, os; warnings.filterwarnings("ignore")
def tab(coin,age,fee):
    p=f"/tmp/alt-{coin}-{age}.pkl"
    if os.path.exists(p): return pd.read_pickle(p)
    R,T=altconv.prep(coin); 
    for a in (1,2,3): altconv.table(R,T,a).to_pickle(f"/tmp/alt-{coin}-{a}.pkl")
    return pd.read_pickle(p)
if __name__=="__main__":
    for coin in sys.argv[1:]:
        fee=.05 if coin=="btc" else .01
        for age in (1,3):
            J=tab(coin,age,fee); J=J[(J.left>=15)&(J.left<=285)&(J.p>=.05)&(J.p<=.97)&(J.p*J["size"]>=2)].copy(); J["e"]=J.f-J.p-fee*J.p*(1-J.p); J["r"]=J.won-J.p-fee*J.p*(1-J.p); J["b"]=J.ts//20; J=J.drop_duplicates(["start","up_buy","b"]); J["fav"]=J.p>=.5
            for fv in (True,False):
                g=J[J.fav==fv]; o=[]
                for lo,hi in ((-.3,-.08),(-.08,-.05),(-.05,-.03),(-.03,-.015),(-.015,0),(0,.015),(.015,.03),(.03,.05),(.05,.08),(.08,.3)):
                    x=g[(g.e>=lo)&(g.e<hi)]
                    if len(x)<40: continue
                    w=x.groupby("start").r.agg(["sum","size"]); m=x.r.mean(); t=m/(np.sqrt(((w["sum"]-w["size"]*m)**2).sum())/len(x)); o.append(f"{100*lo:+.0f}..{100*hi:+.0f}: {100*m:+.1f}c ({t:+.1f}, {len(x)})")
                print(coin,"age",age,"fav" if fv else "dog"," | ".join(o))
