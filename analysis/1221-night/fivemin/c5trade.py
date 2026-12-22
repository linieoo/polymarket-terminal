"""Takers' trades of 5-minute windows against the Binance-seconds model: by edge, and as a bot (hold / sell at fair)"""
import sys; sys.path[:0]=["/home/user/audit/work"]; import numpy as np, pandas as pd, pickle, os, c5, altz, altconv, glob, warnings; warnings.filterwarnings("ignore")
def trades_alts(coin):
    spot,tw,bi,T=altz.load_alt(coin); T=T.drop_duplicates(); s=T.start.values; ok=np.isin(s,tw.index)&np.isin(s+300,tw.index); T=T[ok].copy(); T["K"]=tw[T.start.values].values; T["fin"]=tw[T.start.values+300].values; T["ts"]=T.ts.astype(int); return T[["start","ts","up_buy","p","size","K","fin"]]
def trades_alt5(coin,tag="5m"):
    R=[]
    for f in sorted(glob.glob(f"/home/user/audit/d/alt5/out/alt-{coin}-{tag}-*.csv.zst")):
        x=altz.z_(f); 
        if len(x)==0: continue
        k=x.dropna(subset=["k"]).drop_duplicates("start").set_index("start")[["k","final"]]; x=x[x.start.isin(k.index)]; up=((x.outcome=="Up")==(x.side.str[0]=="B")).astype(int); R.append(pd.DataFrame({"start":x.start,"ts":x.ts.astype(int),"up_buy":up,"p":np.where(x.side.str[0]=="B",x.price,1-x.price),"size":x["size"],"K":k.k[x.start].values.astype(float),"fin":k.final[x.start].values.astype(float)}))
    return pd.concat(R,ignore_index=True)
def table(S,p,T,age,step=300):
    T=T[(T.start>S.t0+90000)&(T.start+step<S.t0+S.n)&(T.ts-age>=T.start)&(T.ts<T.start+step-3)]; P,z,r=c5.fair(S,p,T.start.values,step,T.K.values,T.ts.values,age); J=T.assign(fu=P,z=z,left=T.start+step-T.ts,up=(T.fin>=T.K).astype(int)).sort_values(["start","ts"],kind="stable"); J["f"]=np.where(J.up_buy==1,J.fu,1-J.fu); J["won"]=np.where(J.up_buy==1,J.up,1-J.up).astype(float); return J
def buckets(J,fee,nm):
    J=J[(J.left>=15)&(J.p>=.05)&(J.p<=.97)&(J.p*J["size"]>=2)].copy(); J["e"]=J.f-J.p-fee*J.p*(1-J.p); J["r"]=J.won-J.p-fee*J.p*(1-J.p); J["b"]=J.ts//20; J=J.drop_duplicates(["start","up_buy","b"]); J["fav"]=J.p>=.5
    for fv in (True,False):
        g=J[J.fav==fv]; o=[]
        for lo,hi in ((-.3,-.08),(-.08,-.05),(-.05,-.03),(-.03,-.015),(-.015,0),(0,.015),(.015,.03),(.03,.05),(.05,.08),(.08,.3)):
            x=g[(g.e>=lo)&(g.e<hi)]
            if len(x)<40: continue
            w=x.groupby("start").r.agg(["sum","size"]); m=x.r.mean(); t=m/(np.sqrt(((w["sum"]-w["size"]*m)**2).sum())/len(x)); o.append(f"{100*lo:+.0f}..{100*hi:+.0f}: {100*m:+.1f}c ({t:+.1f}, {len(x)})")
        print(nm,"fav" if fv else "dog"," | ".join(o))
B={"fav 3c hold":dict(m=.03,q0=.5,q1=.97,hold=True),"fav 5c hold":dict(m=.05,q0=.5,q1=.97,hold=True),"fav 3c one buy hold":dict(m=.03,q0=.5,q1=.97,hold=True,nmax=1),"fav 3c sell at fair":dict(m=.03,q0=.5,q1=.97),"both 5c sell at fair":dict(m=.05,q0=.2,q1=.97),"both 8c sell at fair":dict(m=.08,q0=.2,q1=.97)}
def bots(J,fee,nm,l0=15,l1=290):
    for b,k in B.items(): altconv.ev(altconv.run(J,fee,**{**dict(l0=l0,l1=l1,gap=30,nmax=5),**k}),f"{nm} {b}")
if __name__=="__main__":
    src=sys.argv[1]
    for coin in sys.argv[2:]:
        S=c5.Sec(coin); p=pickle.load(open(f"/home/user/audit/work/c5-{coin}.pkl","rb")); T=trades_alts(coin) if src=="alts" else trades_alt5(coin); print("==",src,coin,T.start.nunique(),"windows",len(T),"trades $",round((T.p*T["size"]).sum()))
        for age in (1,3): J=table(S,p,T,age); buckets(J,.01,f"{coin} age {age}"); bots(J,.01,f"{coin} age {age}")
