"""Kalshi's hourly strikes against our fair price: gap to the fair price -> what the taker earned (fee 7% x p x (1-p)).  kalshi_an.py KXBTCD btc | KXETHD eth"""
import sys, glob, io, csv; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, zstandard, hist, vexit, warnings; warnings.filterwarnings("ignore")
from oos import CUT; from vsize import buys
def load(ser,coin):
    M=[]; T=[]
    for f in sorted(glob.glob(f"/home/user/audit/d/hist2/out/k-{ser}-*.csv.zst")):
        nm={}
        for r in csv.reader(io.StringIO(zstandard.ZstdDecompressor().stream_reader(open(f,"rb")).read().decode())):
            if r[0]=="m": nm[r[1]]=r[2]; M.append((r[2],r[3],float(r[4] or 0),float(r[5] or "inf"),r[6],float((r[7] or "nan").replace(",","").replace("$","")),int(r[8]),float(r[9])))
            else: T.append((nm[r[1]],int(float(r[2])),r[5],float(r[3]),float(r[4])))
    M=pd.DataFrame(M,columns=["market","type","lo","hi","result","final","T","volume"]).drop_duplicates("market").set_index("market"); T=pd.DataFrame(T,columns=["market","ts","taker","price","size"]); return M,T
if __name__=="__main__":
    ser,coin=sys.argv[1:3]; M,T=load(ser,coin); G=hist.Fix(coin,CUT[coin]); X=G.X; M=M[(M["T"]<=X.end-60)&(M["T"]>X.s0+20000)]
    avg=lambda t: np.mean([X(t-k) for k in range(1,61)],axis=0); ev=M.groupby("T").final.first().dropna(); base=(ev/avg(ev.index.values)).rename("b"); print(ser,"events",len(ev),"strikes",len(M),"types",M.type.value_counts().to_dict(),"contracts a day",round(M.volume.sum()/max(1,(M["T"].max()-M["T"].min())/86400)),"basis bp mean",round(1e4*(base.mean()-1),1),"sd of its change",round(1e4*base.diff().std(),2))
    prev=base.shift(1).fillna(base.mean()); M["b"]=M["T"].map(prev); M["win"]=(M.result=="yes").astype(float); M=M[M.b.notna()&M.result.isin(["yes","no"])]; real=((M.final>M.lo)&(M.final<=M.hi)); print("result agrees with the final value",round((real==(M.win>0)).mean(),4)); S0=pd.Series(avg(M["T"].values)*M.b.values,index=M.index); print("result agrees with Binance x last basis",round((((S0>M.lo)&(S0<=M.hi))==(M.win>0)).mean(),4))
    M["lo"]=M.lo/M.b; M["hi"]=np.where(np.isfinite(M.hi),M.hi/M.b,np.inf); T=T[T.market.isin(M.index)]; T=T.assign(yes=T.taker=="yes",q=np.where(T.taker=="yes",T.price,1-T.price)).join(M[["T"]],on="market"); T=T[(T.ts<T["T"]-120)&(T.ts>T["T"]-7000)&(T.q>.02)&(T.q<.98)]; T["u"]=T.ts//10; T=T.groupby(["market","u","yes","q"],as_index=False).agg(ts=("ts","min"),size=("size","sum")).sort_values("ts"); print("trades (10 s sums)",len(T),"$ a day",round((T.q*T["size"]).sum()/((M["T"].max()-M["T"].min())/86400)))
    M2=M[["lo","hi","T","win"]].copy(); M2["T"]=M2["T"]-40; A5=[]
    for lag in (1,3,5):
        J=hist.join(G,M2,T[["market","ts","yes","q","size"]],lag); x=.06*J.q*(1-J.q); J["edge"]-=x; J["ret"]-=x; J["hret"]-=x; J["T"]=J["T"].astype(int); A5.append(J)
    pd.to_pickle(A5,f"ks-{coin}.pkl"); J=A5[1]; J=J[(J.left>=4)&(J.q>=.05)&(J.q<=.97)]; b=.9
    for a,c in ((-.5,-.05),(-.05,-.03),(-.03,-.02),(-.02,-.01),(-.01,0),(0,.01),(.01,.02),(.02,.03),(.03,.04),(.04,.06),(.06,.1),(.1,.5)):
        g=J[(J.edge>=a)&(J.edge<c)]
        if len(g)<30: continue
        y=(g.ret-b*(g.ret-g.hret))*g["size"]; u=g.q*g["size"]; w=pd.DataFrame(dict(y=y,u=u,T=g["T"])).groupby("T").sum(); m=w.y.sum()/w.u.sum(); print(f"gap {100*a:+.0f}..{100*c:+.0f}c: {len(g):6d} trades ${u.sum()/((M['T'].max()-M['T'].min())/86400):9.0f} a day, raw {100*(g.ret*g['size']).sum()/u.sum():+.1f}% free {100*m:+.1f}% (t {m/(np.sqrt(((w.y-w.u*m)**2).sum())/w.u.sum()):+.1f})")
    for m in (.02,.03,.04,.06):
        for ag,A in zip((1,3,5),A5):
            P=buys(A,gap=300,nmax=5,l0=4,l1=110,q0=.3,q1=.95,m=m); 
            if len(P)>=30: print(f"either side {100*m:.0f}c, price {ag} s old, five buys: held",vexit.ev([vexit.sell(A,P,9,nxt=0)]),"| sold",vexit.ev([vexit.sell(A,P,0.,nxt=2,minl=1.)]))
