"""15-minute windows of other coins (fee 0.01): either side well under the fair price.  w15.py xrp [15m]"""
import sys, glob; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, hist, vexit, altz, warnings; warnings.filterwarnings("ignore")
from oos import CUT; from vsize import buys
def load(coin,tag="15m",step=900,lags=(1,3,5),d="/home/user/audit/d/alt5/out",files=None,fee=.01):
    x=pd.concat([altz.z_(f) for f in (files or sorted(glob.glob(f"{d}/alt-{coin}-{tag}-*.csv.zst")))],ignore_index=True); k=x.dropna(subset=["k"]).drop_duplicates("start").set_index("start")[["k","final"]].astype(float); x=x[x.start.isin(k.index)]; G=hist.Fix(coin,CUT.get(coin)); X=G.X
    M=pd.DataFrame({"win":(k.final>=k.k).astype(float),"T":k.index+step},index=k.index); M=M[(M["T"]<=X.end-60)&(M.index>X.s0+200)]; A=lambda t:np.mean([X(t-j) for j in range(1,61)],axis=0); M["lo"]=A(M.index.values); M["hi"]=np.inf; fin=A(M["T"].values); print("==",coin,tag,len(M),"windows",pd.to_datetime(M.index.min(),unit="s").date(),pd.to_datetime(M.index.max(),unit="s").date(),"winner agrees",round(((fin>=M.lo)==(M.win>0)).mean(),4),"$ a day",round((x.price*x["size"]).sum()/((x.start.max()-x.start.min())/86400)))
    M["T"]=M["T"]-40; T=pd.DataFrame({"market":x.start,"ts":x.ts.astype(int),"yes":(x.outcome=="Up")==(x.side.str[0]=="B"),"q":np.where(x.side.str[0]=="B",x.price,1-x.price),"size":x["size"]}); T=T[T.market.isin(M.index)&(T.ts>=T.market+5)&(T.ts<T.market+step-100)].sort_values("ts"); R=[]
    for lag in lags: J=hist.join(G,M[["lo","hi","T","win"]],T,lag); J["T"]=J["T"].astype(int); R.append(J)
    return R
if __name__=="__main__":
    coin=sys.argv[1]; tag=sys.argv[2] if len(sys.argv)>2 else "15m"; A5=load(coin,tag); pd.to_pickle(A5,f"w15-{coin}.pkl")
    for ag,A in zip((1,3,5),A5):
        g=A[(A.left>=1.5)&(A.q>=.1)&(A.q<=.95)]; o=[]
        for a,c in ((-.2,-.05),(-.05,-.03),(-.03,-.01),(-.01,.01),(.01,.02),(.02,.03),(.03,.04),(.04,.06),(.06,.1),(.1,.5)):
            h=g[(g.edge>=a)&(g.edge<c)]; 
            if len(h)<40: continue
            y=h.ret-.9*(h.ret-h.hret); w=y.groupby(h["T"]).agg(["sum","size"]); m=y.mean(); o.append(f"{100*a:+.0f}..{100*c:+.0f}c: {100*m:+.1f}c (t {m/(np.sqrt(((w['sum']-w['size']*m)**2).sum())/len(h)):+.1f}, {len(h)})")
        print(f"price {ag} s old, gap -> earns a share | "+" | ".join(o))
        for m in (.03,.04,.06):
            P=buys(A,gap=60,nmax=5,l0=1.5,l1=14.5,q0=.2,q1=.9,m=m)
            if len(P)>=30: print(f"   {100*m:.0f}c, up to 5 buys a minute apart: sold",vexit.ev([vexit.sell(A,P,0.,nxt=2,minl=.5)]),"| held free",vexit.ev([vexit.sell(A,P,9,nxt=0)]).split("free")[1].split("|")[0])
    A=A5[0]; g=A[(A.edge>=.04)&(A.q>=.2)&(A.q<=.9)&(A.left>=1.5)]; print("takers' money at 4c+ gaps $",round((g.q*g["size"]).sum()/((A["T"].max()-A["T"].min())/86400)),"a day")
