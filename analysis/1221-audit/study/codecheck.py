"""The model in the code against the study's numbers, on recorded prices: z of every second of some 5m windows."""
import sys, glob, os
sys.path.insert(0,"/home/user/polymarket-terminal/src")
import numpy as np, pandas as pd
from pxlib import zread, D
from polysim.events import PriceTick
from polysim.strategy.fair import TwapModel
hrs=sys.argv[1:]
xs=[zread(f"{D}/audit2/px-{h}.csv.zst",dtype=str,keep_default_na=False) for h in hrs]
d=pd.concat(xs); d=d[(d.src!="gamma")&~((d.src=="cl")&(d.variant!="spot"))]
src=d.src.map({"cl":"chainlink","co":"coinbase","bi":"binance"}).values; recv=d.recv_ms.astype(float).astype("int64").values; ts=d.ts.astype(float).astype("int64").values; px=d.price.values
o=np.argsort(recv,kind="stable")
R=pd.read_pickle("R.pkl"); R=R[R.len==300]; R["sec"]=(R.start+R.len-R.left).astype(int)
off=pd.read_pickle("off.pkl"); off["start"]=off.index.str.rsplit("-",n=1).str[1].astype(int); K=off[off.index.str.contains("-5m-")].set_index("start").k
m=TwapModel(vol=2,lead=True,twap_err0=0.5); m1=TwapModel()
Rz=R.set_index("sec").zv; t0=recv[o[0]]//1000+1; nxt=t0; out=[]
import time; T0=time.time()
for i in o:
    while recv[i]>=nxt*1000:
        st=nxt//300*300
        if st in K.index and nxt in Rz.index and nxt-t0>5500 and nxt-st>12:
            f=m.fair(nxt*1000,st,st+300,K[st],"official")
            if f: out.append((nxt,st+300-nxt,(f.mean-f.k)/f.sd,Rz[nxt],f.sd,f.mean))
        nxt+=1
    t=PriceTick(asset="btcusd",ts=int(ts[i]),source=src[i],price=px[i]); m.on_tick(t)
X=pd.DataFrame(out,columns=["sec","left","code","study","sd","mean"]); X["diff"]=X.code-X.study
print("seconds",len(X),"in",round(time.time()-T0),"s; corr",X.code.corr(X.study).round(5)); print(X["diff"].abs().describe(percentiles=[.5,.9,.99]).round(4).to_string())
print("ratio of |z| (|z|>1):",(X.code/X.study)[X.study.abs()>1].describe(percentiles=[.01,.1,.5,.9,.99]).round(3).to_string())
g=X[X.left.between(20,120)]; print("z>=2 both",((g.code.abs()>=2)&(g.study.abs()>=2)).sum(),"code only",((g.code.abs()>=2)&(g.study.abs()<2)).sum(),"study only",((g.code.abs()<2)&(g.study.abs()>=2)).sum())
X.to_pickle("codecheck.pkl")
